# Copy and export control

## 1. Objective: controlling which data crosses which boundary

Copy and export control consists of requirements governing copying, generating exports, downloading, and transferring data from a system to another location or subject.

An account may be permitted to view individual profiles to perform work yet barred from downloading the entire customer list. Someone authorized to export aggregate reports is not automatically authorized to export phone numbers, internal notes, or another tenant's data.

Therefore, specifications must separate actions:

- Viewing data inside the application.
- Copying a value or set of values through application-provided features.
- Creating an export by defined filters, fields, and formats.
- Viewing status, canceling jobs, and retrieving an export's artifacts.
- Sharing, printing, or transferring data to external systems if those flows fall in scope.

Control goals include preventing unauthorized access, curbing bulk data extraction, limiting generated copies, and providing investigative evidence. Requirements must state which data may leave the system, who performs the action, via which channel, during which window, and under what limits.

Still-vague requirement example:

> Block copying and allow only users with export permission.

More verifiable phrasing:

> The export-creation API accepts only users with permission to export the corresponding dataset in the current tenant. Exports contain only rows and columns permitted by policy. The download API must check current permissions on that specific artifact before returning contents.

This lesson focuses on turning these objectives into security requirements, architectural decisions, and acceptance criteria.

## 2. Data flow map and action matrix

### 2.1. Paths capable of creating copies

An export feature can traverse many components:

```text
User
    → UI / job-creation API
    → queue
    → worker reading source data
    → temporary file or staging area
    → artifact store
    → download API / sharing link
    → recipient's device or system

Other paths to inventory:
    copying from data tables, paginated APIs, scheduled reports,
    printing and PDFs, email attachments, support tools,
    logs, traces, backups, integrations, and admin jobs.
```

If the system disables the “Export” button yet the list API returns every field with arbitrary pagination limits, data still has a way out. Inventories must track real access capabilities, not just UI feature names.

### 2.2. Illustrative permission matrix

Suppose a multi-tenant customer management application:

| Subject | View profile | Copy via app feature | Create export | Download artifact |
|---|---|---|---|---|
| Support staff | Assigned profiles; masked phone | Masked value only | Not permitted | Not permitted |
| Analyst | Reports within assigned scope | Displayable metrics | Approved report schema only | Artifacts within scope and authorized recipients |
| Business manager | Profiles within managed scope | Per field permissions | Business exports per policy | Requires current permission check |
| Export worker | Data needed for valid job | Not applicable | Executes assigned job | Does not automatically distribute all artifacts |
| Infrastructure admin | Per operational duties | Per separate policy | No automatic business permission | Store read rights must be controlled separately |

This table is a design example. Projects must define permissions by data, tenant, business relationship, purpose, and needed environmental conditions.

View permission is one input to export decisions. Projects may require dedicated export permissions, step-up authentication, or approvals for high-impact data types. Those conditions must tie to risk with clear criteria rather than merely adding a generic confirmation dialog.

## 3. Threat model for copy and export

| Risk | Specific scenario | Control to specify |
|---|---|---|
| R1: functional privilege escalation | View-only user calls export-creation API directly | Server-side export permission checks |
| R2: data scope escalation | Altering tenant, filters, object IDs, or column lists | Row and field scope derived from trusted context |
| R3: accessing another person's artifact | Swapping job ID or artifact ID | Object-level permission checks on every related endpoint |
| R4: permissions change mid-run | User's permissions revoked while job sits in queue | Re-check policy at execution and distribution checkpoints |
| R5: download link leakage | Links appear in logs, chat, or browser history | Suitable distribution mechanism, expiration, and access-secret protection |
| R6: bulk extraction | Splitting across many jobs, pages, or concurrent requests | Cumulative quotas and behavior detection across related channels |
| R7: intermediate copies exposed | Failed files, incomplete objects, or backups read | Store permissions, storage protection, and copy lifecycles |
| R8: exported content triggers harm on open | User-entered strings interpreted as spreadsheet formulas | Format generation rules and testing on target software |
| R9: missing trail or logs contain data | Unknown who downloaded file; logs retain export content | Event-based audits, data minimization, and read restrictions |
| R10: recovery reopens old data | Restore brings back expired or revoked artifacts | Reconcile distribution state before serving |

Models must cover both outsiders using compromised accounts and insiders holding partial valid permissions. For subjects already permitted to read content, bulk-export controls curb scale and boost detection; they do not eliminate every way of recording visible content.

## 4. Controls at the server boundary

### 4.1. Check action, rows, and fields

An export authorization decision must combine at least:

```text
identity
    + tenant and relationship to data
    + permission to perform export action
    + data row scope
    + allowlist of output fields
    + purpose and extra conditions if any
    + quotas and system state
```

Never take tenant or role from request bodies as authorization grounds. The server must reconcile verified auth context, managed relationships, and current policy.

Client-supplied column lists must be checked. If a user requests columns beyond their rights, the contract must specify rejecting the entire request or generating a constrained schema with appropriate notice. An easily testable choice is rejecting invalid requests before creating jobs.

For large datasets, put permission scope inside queries or controlled data-access layers. Never fetch broader datasets than permitted and rely on UI code to filter.

OWASP recommends validating permissions on every request and making authorization decisions on trusted servers. See [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html#validate-the-permissions-on-every-request).

### 4.2. Cover every lifecycle endpoint

Permissions must be checked for job creation, status reads, cancellation, export listing, metadata retrieval, file download, and creating or using share links. Metadata alone can disclose customer names, report types, or record counts.

Unguessable job IDs reduce enumeration risk without replacing authorization. Test cases where someone knows another user's valid ID.

If features rely on session cookies, state-changing requests such as creating or sharing exports need CSRF protection per architecture. Cookie authentication alone does not prove a request reflects valid user intent.

### 4.3. Output schemas must be independent of storage layout

Using an explicit export schema prevents new internal columns from drifting into files when source tables change. Every column needs a name, type, transform rule, and export-permission condition.

If the UI shows only masked phone numbers, APIs serving the UI must return the permitted form. Keeping real numbers in JSON and hiding them via CSS exposes data right at the client boundary.

Projects may let a role export full values under a separate permission. That decision must appear explicitly in policy and audits; never infer it from profile-view rights.

## 5. Clipboards, UI, and user devices

### 5.1. Application-provided copy features

A “Copy” button can format and select only the permitted value to copy. Requirements must state whether copied values are display values, masked values, or another approved representation.

For example, when a user sees only `09******12`, the copy action must not pull the full phone number from a hidden attribute. Tests must inspect payloads and clipboard contents rather than just watching the UI.

“Copy button clicked” events log only actions taken through app controls. They do not prove every instance of copying data was observed.

### 5.2. Limits of web controls

Disabling context menus, keyboard shortcuts, or text selection alters casual interaction without creating a protection boundary for data already sent to the client. Content can be taken from responses, developer tools, screenshots, or screen recording.

Therefore, constrain product claims. One can verify the app offers no copy button or sends no out-of-scope fields; never promise an unmanaged browser cannot create copies.

Watermarks carrying document or recipient IDs can aid traceability and remind users of handling duties. They do not stop copying and must not inject unnecessary personal info.

### 5.3. Managed-device environments

If a project uses DLP, managed browsers, or native apps with device policies, specifications must state:

- Which devices, source apps, target apps, and channels fall in scope.
- Which actions are blocked, warned, or audit-only.
- How management status and policy sync are verified.
- Behavior when devices go offline, agents fail, or status is unverifiable.
- Which scoped, time-bound, owner-assigned exceptions exist.

Controls on corporate devices do not cover personal devices automatically. These deployment limits belong in requirements and acceptance plans.

## 6. Background exports: authorization and state must follow the job

### 6.1. Illustrative processing flow

```mermaid
flowchart LR
    A["Authenticate and validate request"] --> B["Create scoped job"]
    B --> C["Worker checks execution permissions"]
    C --> D["Read data and create private artifact"]
    D --> E["Validate output and publication rights"]
    E --> F["Artifact ready"]
    F --> G["Check current download permissions"]
    G --> H["Distribute and audit"]
    F --> I["Expired or revoked"]
```

A job must bind to requester, tenant, data scope, schema, format, policy, timestamp, and approval conditions where applicable. Workers receive jobs over authenticated channels and never use client-supplied claims to elevate privileges.

Policy versions help explain past decisions. Recording an old version does not permit ignoring a current permission revocation.

### 6.2. Specify re-check checkpoints

Simulated timeline:

```text
10:00  user U creates export request
10:02  U's export permission is revoked
10:05  worker starts job
10:10  artifact is created
10:15  U requests download
```

Projects must choose policy for this scenario. For sensitive data, one option checks current permissions before the worker reads sources, before transitioning the artifact to ready, and before starting each download.

Clarify permissions regarding the data snapshot: does the export use scope from request time or current scope at execution time? If scope narrowed, the system can cancel the job or regenerate under new rights. Never silently retain old scope when contracts require revocations to take effect.

For running jobs or streams, requirements must specify whether mid-flight checkpoints occur, effective deadlines for permission shifts, and handling of already-transmitted data. Checking only at start cannot recall bytes already delivered to recipients.

### 6.3. Retries and incomplete files

Retried jobs can produce duplicate objects, double-count quotas, or publish truncated files. Designs need run IDs, proper state transitions, and idempotency rules.

Artifacts being written must stay in an undistributed zone. Only after schema, row count, size, and policy checks finish may they move to downloadable status.

On job cancellation or worker failure, incomplete files follow cleanup policies. An object existing in storage does not mean users are allowed to download it.

## 7. Artifact distribution and download-link lifecycles

### 7.1. Pick a model matching revocation requirements

Two common models need separate evaluation:

| Model | Primary checkpoint | What must be verified |
|---|---|---|
| Download via authenticated service | Service checks caller, tenant, artifact, and current permissions | All retrieval paths, including resume or range requests if supported, follow policy |
| Signed link directly to object store | Store checks signature, delegated rights, and link expiration | Link holders can reuse within granted scope; app permission changes may stay unknown to store |

Concretely, Amazon S3 docs describe presigned URLs as bearer tokens usable multiple times until expiration. Expiration is checked when requests start; an already-started download can continue past expiration. See [Amazon S3 — Download and upload objects with presigned URLs](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html).

Provider traits are design inputs, not universal defaults across platforms. If requirements demand blocking new downloads right after app permission revocation, use a distribution path that actually checks that state or an equivalent provable mechanism.

### 7.2. “Single-use download” needs concrete definition

A signed URL is not automatically single-use. If business rules require single use, define the consumed unit—ticket, download session, or whole artifact—along with atomic consumption.

Answer further:

- Can two concurrent requests with the same ticket both succeed?
- Do network drops allow retrying, and how must retries authenticate?
- Do range requests or resumes share the same download session?
- Is the ticket consumed when streaming starts or when it completes?
- At which points are current permissions re-checked?

Servers can log bytes sent and connection status. That does not prove the user saved the file cleanly or opened its contents.

### 7.3. Curb extra copies and leaks across distribution paths

Artifact stores must be private by default, allowing only authorized workloads to write or serve data. Users must not read raw object paths directly when architecture requires passing through app permission checks.

Avoid putting sensitive data in filenames, object keys, or URLs needlessly. Never log full URLs bearing access secrets into logs, error messages, or analytics.

Example headers for a CSV download with server-controlled filename:

```http
Content-Type: text/csv; charset=utf-8
Content-Disposition: attachment; filename="customer-report.csv"
Cache-Control: no-store
X-Content-Type-Options: nosniff
```

These headers guide response handling and caching. They neither grant authorization nor delete copies recipients downloaded. RFC 9111 also notes `no-store` is not sufficient on its own to guarantee privacy. See [RFC 9111, section 5.2.2.5](https://www.rfc-editor.org/rfc/rfc9111.html#section-5.2.2.5).

Download expiration, object deletion timing, and backup retention are three distinct requirements. Expiration checks belong on the serving path; never wait for cleanup jobs to start denying downloads.

## 8. Content safety and output formats

### 8.1. Export right schema and permitted data

An artifact might drop customer names yet carry emails in hidden sheets or notes inside document properties. Specifications must cover the whole package: primary data, secondary sheets, filenames, metadata, and attachments.

If policy requires masking data, transformation must run prior to writing the artifact. Masking only on preview pages leaves generated files unchanged.

For PDFs or images, distinguish drawing an overlay box from removing underlying source content. Acceptance must test selecting, extracting, or reading residual data in artifacts per project tools and formats.

### 8.2. CSV and formula injection

When untrusted data exports to CSV, spreadsheet software may interpret certain strings as formulas. A harmless test string is `=3*7`. Delimiters, quotes, and control characters can also alter cell boundaries.

Requirements must separate validated numeric columns from untrusted text columns. For text, define representation policies suited to target software, check leading characters that trigger formulas, and handle CSV syntax properly.

Quoting alone is insufficient for all cases; handling depends on applications and save/reopen workflows. OWASP notes there is no single CSV sanitization strategy safe across every software package and consumer. See [OWASP — CSV Injection](https://community.owasp.org/attacks/CSV_Injection).

Another option is typed-cell formats writing untrusted text explicitly as string cells without auto-creating formulas or external links. Still test final artifacts in all supported software.

### 8.3. Transformations must preserve business meaning

Format-safety measures can alter values downstream systems receive. Thus, specifications must state whether outputs target humans opening spreadsheets or machine-to-machine integrations, along with encoding and re-import rules.

Never blindly mangle a valid negative number into nonsense text just because it starts with a minus sign. Instead, define column types, value domains, and serialization per schema.

## 9. Quotas, detection, and error behavior

### 9.1. Quotas must cover cumulative extraction

Capping 5,000 rows per file does not stop someone from creating 100 small files. Specify quota dimensions: user, tenant, data class, time window, concurrent jobs, and actual data volume.

For example, count record-views exported. Exporting the same record twice counts as two units. If the project prefers counting unique individuals, specify a distinct identification and accounting method.

Concurrent requests must share consistent reservation or quota-update mechanics. Rules must cover retries, canceled jobs, empty results, and failures after generating partial data.

If row counts are known only at runtime, enforce limits while building the artifact. Never let files exceeding quota become downloadable just because initial estimates were lower.

### 9.2. Viewing channels can become bulk extraction paths

Paginated APIs, search, reports, and exports can expose slices of the same data. Requirements must consider combining channels, especially when someone loops filters or scrapes every page automatically.

Traffic rate limits and data-volume quotas serve different scopes. Someone scraping slowly can still extract large volumes over time.

Anomaly detection needs concrete signals and responses: volume spikes, repeated denials, filter slicing, or access outside normal operating windows. Tune rules to business workflows to avoid arbitrarily blocking legitimate tasks.

### 9.3. Supporting-service errors need explicit policy

If permissions cannot be determined, exports must never fall back to allow-by-default. For quotas, audits, and approval services, projects also decide behavior on timeouts or stale state.

One design holds jobs pending and withholds distribution until release events persist durably per contract. If using buffers or outboxes, specify capacity, durability, overflow handling, and forwarding deadlines.

Never dump raw data into error messages for debugging. Correlation IDs and error codes aid investigation without creating another copy of the export file.

## 10. Measurable requirement examples and risk traceability

### 10.1. Assumptions of the illustrative application

The customer management app in this lesson selects these limits:

- Each CSV export holds at most 5,000 data rows, excluding the header row.
- Each user may export at most 20,000 record-units into successful artifacts per UTC day across all tenants they access.
- Each user has at most one queued or running job; each tenant at most three such jobs.
- Ready artifacts may begin downloading for 10 minutes; reject new download requests afterward.
- Permission revocations apply to new download requests within at most 30 seconds of revocation commit.
- Artifacts and intermediate files in operational stores purge within 24 hours after expiration, cancellation, or failure; backups follow separate retention.
- Audit events retain for 90 days under separate access permissions.

**Numbers are illustrative assumptions for this lesson, not mandatory thresholds from OWASP, HTTP, or providers.** Real projects must choose thresholds matching risk, business need, and architectural capability.

To meet the 30-second revocation goal for new downloads, the example uses an authenticated download service checking current permissions rather than a 10-minute direct-access link.

Daily quotas reserve capacity for active jobs and reconcile upon completion. In this example, jobs failing before artifact creation release reservations; compute cost and attempt counts have separate limits to prevent resource abuse. Successful jobs canceled or expired afterward do not refund consumed quota.

### 10.2. Requirement and evidence matrix

| Code | Risk | Specific requirement | Acceptance evidence |
|---|---|---|---|
| CE-01 | R1 | Job-creation API rejects users lacking matching export permission | Direct API calls from view-only accounts denied; zero jobs or artifacts created |
| CE-02 | R2 | Row and field scope stays within requester permissions and export policy | Tampering tenant, filters, and sensitive columns never expands output; artifact checked against permission-labeled test data |
| CE-03 | R3 | All job and artifact endpoints enforce object-level authorization | Knowing another's ID cannot read sensitive status, metadata, or content; cannot cancel out-of-scope jobs |
| CE-04 | R4 | Check permissions before reading sources, publishing artifacts, and starting downloads | Revoking rights while queued or running cancels jobs or blocks artifact distribution per contract |
| CE-05 | R4 | New download requests starting >= 30 seconds after revocation commit are denied | Replay requests across nodes, including lagging nodes; past deadline with unverifiable state denies |
| CE-06 | R5 | Artifacts download only via authenticated paths; expire 10 minutes after turning ready | Direct object reads fail; download requests at or after `expiresAt` denied even before object deletion |
| CE-07 | R6 | Max 5,000 rows/file; 20,000 daily quota; concurrent job limits enforced consistently | Test 5,001 rows, concurrent jobs, tenant switches, retries, and UTC midnight boundary without exceeding limits |
| CE-08 | R7 | Protect staging and artifact stores; incomplete files undistributed; purge within 24h | Simulate worker crashes and job cancellations; verify read permissions and cleanup jobs including leftovers |
| CE-09 | R8 | Untrusted text fields follow anti-formula policy on supported software | Open files holding test formulas, delimiters, and control chars; verify cell types and save/reopen flows in scope |
| CE-10 | R9 | Audit create, deny, start, complete, publish, download start, cancel, and expire | Reconcile events via job ID, artifact ID, and attempt ID; zero source rows or credentialed links logged |
| CE-11 | R10 | Restores uphold revocations and expirations before opening distribution | Restore snapshot with previously valid artifact; new requests denied if current state forbids |
| CE-12 | R2, R9 | Copy feature returns only permitted field representations | Account permitted masked numbers cannot fetch raw values via copy button, API responses, or hidden page data |

Each requirement needs an owner, enforcement component, and retained evidence. The table describes what to verify; it does not claim any real app passed these checks.

### 10.3. Acceptance criteria for permission changes

```gherkin
Given artifact A belongs to tenant T and remains within download window
And user U previously held permission to download A
When U's permission-revocation transaction commits at t0
Then all new download requests by U starting from t0 + 30 seconds are denied
And direct object access cannot bypass the check
And denial events contain neither artifact contents nor access secrets
```

This criterion covers new downloads. If business needs require halting active streams, add separate requirements for mid-stream re-checks, closing streams, and limits on already-sent data.

### 10.4. Acceptance criteria for concurrent quotas

```gherkin
Given U has consumed 17000 record-units in the current UTC day
When two concurrent requests each request exporting 3000 rows
Then at most one job holds a quota reservation and is accepted
And total consumed plus reserved quota never exceeds 20000
And retries of the same request create no extra artifacts beyond idempotency contract
```

Dates are counted at job acceptance in this example; reservations and reconciliations attach to that same UTC day bucket even if the job finishes after midnight. Projects may pick differently yet must document and test clearly.

## 11. Logging, operations, and recovery

### 11.1. Audits must explain the decision chain

Illustrative event containing no customer data:

```json
{
  "eventType": "EXPORT_DOWNLOAD_STARTED",
  "jobId": "job-example-17",
  "artifactId": "artifact-example-17",
  "attemptId": "attempt-example-2",
  "actorId": "user-example-9",
  "tenantId": "tenant-example-a",
  "policyVersion": "export-policy-example-4",
  "rowCount": 2400,
  "result": "ALLOWED",
  "correlationId": "request-example-83"
}
```

IDs and counts remain metadata potentially needing protection. Only staff with appropriate operational, investigative, or audit duties may access them per policy.

Distinguish download requested, transfer started, server-side transfer completed, and user actually received the file. Never record an accepted request as “user read the data.”

Logging requirements must state storage location, read/write rights, integrity, retention, and reconciliation when workers or networks fail. Never log raw queries holding sensitive data, full request bodies, or token-bearing URLs merely for debugging convenience.

### 11.2. Recovery must not reopen disallowed artifacts

Suppose a 09:00 snapshot holds an artifact in ready state, while at 09:10 the artifact was revoked for wrong data scope. Restoring the old snapshot can restore both the object and old status.

Before opening distribution, the system must reconcile revocations, expirations, current permissions, and affected artifacts. When lacking sufficient data to confirm distribution eligibility, download paths must stay closed until handled per procedure.

Purging objects in primary storage also does not prove versions, replicas, or backups lost the data. Deletion scope and deadlines must be defined per copy type.

### 11.3. When out-of-scope exports are discovered

Procedures must support halting further distribution, scoping artifacts, identifying who received access or began downloads, and investigating root cause.

If leaked via link, address remaining link accessibility per actual mechanism. If due to permissions, fix authorization decisions and review jobs created under identical conditions.

Deleting artifacts or revoking permissions cannot recall copies already sent to recipient devices. Incident response scope and reporting must reflect that limit.

## 12. Items to clarify before acceptance

| Still-vague statement | What to add |
|---|---|
| “Disallow copying data” | Channels, device types, data sent to clients, and real enforcement ability |
| “View permission allows export” | Action rights, schemas, row scope, volume, and permitted purposes |
| “Link is safe for 10 minutes” | Who holding link can use it, use counts, expiration checkpoints, revocability |
| “Job checked permissions” | Checks at creation, execution, publication, download, and permission changes |
| “5,000-row limit” | Per-file vs. cumulative, quota-accounted identity, retries, concurrency, equivalent channels |
| “Delete exports after one day” | When downloads stop, when objects purge, and retention across copies |
| “Log thoroughly” | Events, outcome meanings, prohibited log fields, read rights, audit-failure handling |
| “CSV is escaped” | Column types, target software, test strings, and save/reopen behavior |

A copy and export control specification must connect **data → action → subject → permission scope → distribution path → copy lifecycle → test evidence**. With that chain, engineering can assess whether UI, API, worker, or storage changes open new data-extraction paths outside requirements.
