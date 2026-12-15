# Identifying Data Flows

## 1. What Is a Data Flow and Why Identify It Before Writing Security Requirements?

A **data flow** describes how data moves from which source to which destination, through which processing components, and within which business and access-permission context.

A flow is more than “browser calls API.” For security analysis, you need to know:

- Which data is sent, received, transformed, or newly created?
- Who initiates and which component actually executes the operation?
- Which trust boundaries does the data cross?
- At each point, who can read, modify, or copy the data?
- Is data persisted in databases, queues, temporary files, logs, or backups?
- On failure, retry, or recovery, where else does data go?

For example, an “export invoice” feature can generate flows for: receiving the export request, writing the job to a queue, reading invoices, creating a file, storing the file, returning a download path, downloading the file, logging audit events, and backing up. Drawing a single arrow “user → system” misses many places where data could leak.

In security requirements design, data flows help translate general goals into concrete obligations:

| Goal | Data-Flow Question | Potential Requirements |
| --- | --- | --- |
| Maintain confidentiality | Who receives the original and any copies? | Field limits, read permissions, and tenant scoping |
| Maintain integrity | Who can alter data between source and destination? | Source validation, schema checks, action permissions, and consistency |
| Maintain availability | What does the flow depend on; can it stall or lose data? | Load limits, error handling, retries, and recovery |
| Maintain traceability | Where are trails created; can they be lost or contain secrets? | Audit events, correlation IDs, and data exclusion rules |
| Enable revocation | Which copies or links still work after revocation? | Permission checks at time of use and validity bounds |

The needed result is not merely a pretty diagram. It is a **model clear enough to identify risks, assign responsibilities, and select verification points**.

## 2. Finalize Model Context and Scope

Consider an invoice management portal for multiple enterprises. Each enterprise is a **tenant** with its own data and permission scope.

A member can read invoices within granted scope, request export generation, check job status, and download result files. Tenant administrators can grant or revoke member permissions. The system builds files via a background job and has logs plus backups.

### 2.1. Illustrative Scope

| In Analysis Scope | Dependencies or Items Requiring Additional Models |
| --- | --- |
| APIs to read invoices, create/query export jobs, download exports | Mechanisms to issue, rotate, and recover credentials |
| Tenant permission management APIs | Identity verification procedures outside service interface |
| Invoice and permission databases | Detailed networking and infrastructure per environment |
| Queues, workers, temporary files, and export store | How providers internally manage storage services |
| Logs, audit events, and related backups | Customer support procedures if not yet surveyed |
| Recovery procedures and business reopening conditions | Uninformed or unconfirmed integrations |

In the example, assume the API receives identity assertions from the chosen authentication mechanism. **Never assume client-asserted identity or tenant is already trustworthy.** How those assertions are issued, verified, and revoked must be clarified by a separate authentication-flow model when specifying the entire system.

“Dependency” or “outside deployment scope” does not mean dropping from analysis. Data interfaces, responsibilities, assumptions, and behavior on dependency failure must still be recorded. An external system can hold sensitive data or determine the correctness of an in-scope flow.

### 2.2. Record Knowns and Unknowns Clearly

Before drawing, record:

- Business purpose and user operations performed.
- Assets, data types, and owners needing protection.
- Components managed by the team and components managed by others.
- Environment being modeled.
- Assumptions, confirmation sources, and open questions.
- Version or point in time the model reflects.

For example, “worker uses a service identity to read data” differs from “worker may read only data of the tenant in the job.” The first statement does not prove the second. If the scope-restriction mechanism is unknown, record it as an item needing verification.

## 3. Identifying Components of a Data Flow Diagram

A **Data Flow Diagram (DFD)** shows external entities, processes, data stores, and data flows among them.

| Element | Meaning | Example |
| --- | --- | --- |
| External entity | Principal or system sending or receiving data outside scope under review | Member, administrator, identity system |
| Process | Activity receiving, transforming, validating, or creating data | Invoice API, export generation worker |
| Data store | Place holding data for reuse | Database, queue, file store, logs, backups |
| Data flow | Data moving from source to destination | Export request, invoice list, file content, events |
| Trust boundary | Point where assumptions about identity, permissions, or control change | Client into service, service into data store, data crossing to another operator |

A queue is both a communication medium and a holder of messages. If retention, re-reading, or retries have security significance, represent it as a data store or clearly describe its retention properties.

### 3.1. Trust Boundaries Are Not Only Network Lines

Trust boundaries can exist between:

- User-controlled browser and API.
- Two tenants sharing a service.
- A lower-privilege service and a worker using an identity with broader privileges.
- Application and log system operated by another team.
- Live serving data and backups accessed via recovery procedures.
- Regular users and support or admin accounts.

Two components on the same internal network do not automatically trust all data from each other. A tenant ID traveling over an internal network may still originate from untrusted input.

Conversely, a connection protected in transit addresses only part of the risk. It does not prove the recipient is authorized to receive the data or that the data is permitted to be stored at the destination.

### 3.2. Distinguishing from Other Diagrams

A DFD focuses on **data and where data travels**. It does not by itself fully represent:

- Ordering, timing, or branching conditions like a sequence diagram.
- Detailed physical deployment topology and network configurations.
- Every execution step in source code.
- Atomicity between business updates and audit logging.

When ordering affects security, add descriptions or sequence diagrams. When deployment location alters permissions or operational principals, add deployment diagrams. Do not try to cram everything into one figure.

## 4. Process for Identifying Data Flows

### Step 1: Start from Business Behaviors

List operations meaningful to users or operations:

- Viewing details and searching invoices.
- Creating exports, checking status, downloading, or canceling exports.
- Granting and revoking permissions.
- Processing background jobs.
- Recording and querying audit events.
- Backing up, restoring, and handling incidents.

For each operation, trace from initiation to final outcome. Do not stop once the API returns a response, because background jobs may continue processing data afterward.

### Step 2: Find Sources, Processors, and Recipients

Ask in sequence:

1. Where does the data originate?
2. Which component receives it?
3. What does that component validate or transform?
4. Is anything written to a store?
5. Which component or principal receives the result?
6. Are there side paths for logs, errors, notifications, or backups?

Distinguish the **business initiator** from the **technical executing identity**. User A requesting an export does not mean the worker runs under A's privileges. The worker may use a broader service identity; the mechanism preserving A's permission scope must be explicitly stated.

### Step 3: Name Data by Content

An arrow labeled “HTTPS” tells only the intended transport. An arrow labeled “request” still fails to identify the data needing protection.

More useful names are:

- Export creation request: job ID, invoice scope, identity reference.
- Export job: job ID, tenant, requester, filters.
- Invoice data: invoice ID, customer info, amount.
- Export file: selected contents and ownership metadata.
- Audit event: principal, operation, resource, outcome, timestamp.

Flow names should describe data; protocols, formats, and protection mechanisms go into detailed profiles. If unknown, write “unconfirmed” rather than turning design intent into assumed reality.

### Step 4: Track Transformations and Copies

Data can change format or be combined:

| Input Data | Transformation or Copy | What to Examine |
| --- | --- | --- |
| Invoices in database | CSV file or spreadsheet | Are extra fields or extra tenants exported? |
| File reference | Download link | Does possessing the link count as having download permission? |
| Request with token | Error logs | Is the token logged? |
| Multiple invoices' data | Aggregated report | Does aggregation still expose protected information? |
| Live data | Backups | Who may restore and how are post-restore permissions determined? |
| Job message | Redelivered copy or dead-letter queue | Is it retained longer or readable by others? |

Encryption, hashing, tokenization, or aggregation does not automatically render data non-sensitive. Evaluate based on input data, re-linkability, and usage permissions of the result.

### Step 5: Identify Boundaries and Control Points

For each flow, mark where any of the following change:

- Principal controlling data.
- Executing identity.
- Access permissions.
- Tenant or data scope.
- Storage and operational mechanisms.
- Level of trust placed in inputs.

Then raise questions about protection requirements. You do not need to pick a technology solution immediately. For instance, before choosing a message protection mechanism, you must know who may produce messages, who may read them, and which fields determine data scope.

## 5. Illustrating the Invoice Export Flow

The diagram below depicts the slice for creating and downloading exports. Login, permission management, logging, and recovery flows must also be documented; they do not disappear merely because the diagram focuses on the main business path.

~~~mermaid
flowchart LR
    U["Tenant member"]
    subgraph Service["Invoice service scope"]
        API["P1: Invoice API"]
        Q[("D1: Job queue")]
        W["P2: Export generation worker"]
        DB[("D2: Invoices, permissions, job status")]
        OBJ[("D3: Export store")]
    end
    U -->|"F01: request and identity assertions"| API
    API -->|"A01: query permissions and jobs"| DB
    DB -->|"A02: permission and job data"| API
    API -->|"F02: export command"| Q
    Q -->|"F03: export job"| W
    W -->|"F04: query data scope"| DB
    DB -->|"F05: invoice and permission data"| W
    W -->|"F06: export file and metadata"| OBJ
    W -->|"F07: status and file reference"| DB
    API -->|"F08: file read request"| OBJ
    OBJ -->|"F09: file content"| API
    API -->|"F10: result or download content"| U
~~~

The box “Invoice service scope” shows the analysis boundary; **it does not prove internal components share the same trust level**. Inside the box, boundaries still exist between the API, worker, queue, and data stores depending on each component's identity and permissions.

The illustration chooses downloading through the API. If the actual deployment downloads directly from the file store, replace with the real flow and analyze permissions at that download point.

### 5.1. Business Flow Catalog

| ID | Source → Destination | Primary Data | Security Questions to Clarify |
| --- | --- | --- | --- |
| F01 | Member → API | Request, filters, resource ID, identity assertions | Which data is client-asserted, how is identity verified? |
| A01 | API → database | Queries for permissions and job metadata | Are queries scoped to the rightful tenant and resource? |
| A02 | Database → API | Permissions, status, job owner principal | Which data does the API use to allow or deny? |
| F02 | API → queue | Export command and job context | Who alone is permitted to create valid commands? |
| F03 | Queue → worker | Job message | What does the worker rely on to determine authorized scope? |
| F04 | Worker → database | Invoice and permission queries | Can the service identity be used to read out of scope? |
| F05 | Database → worker | Necessary invoice and permission data | Are extra fields or extra tenants fetched? |
| F06 | Worker → export store | File contents and metadata | Is the file tagged with rightful tenant, grantee, and expiration? |
| F07 | Worker → database | Status and result reference | Can a file be attached to the wrong job? |
| F08 | API → export store | Request to read an object | Is the target object resolved from a trusted mapping? |
| F09 | Export store → API | File contents | Were permissions verified before streaming content? |
| F10 | API → member | Result, status, or file | Can another tenant's data, references, or errors leak? |

F01 and F10 represent grouped flows in the overview diagram. When writing detailed profiles, split into branches such as **F01-CREATE**, **F01-STATUS**, **F01-DOWNLOAD** and corresponding responses. They have different data, authorization conditions, and outcomes.

If the API must create a job record before pushing the command, add that record-writing flow. If confirmation messages, caches, or callbacks exist, add them too. Diagrams are models to verify against reality, not grounds to deny undrawn flows.

### 5.2. Keeping High-Level and Detailed Views Consistent

You may start with a single process “invoice system,” then decompose it into API, worker, and data stores.

When decomposing, inbound and outbound data at the overview level must be accounted for at the detailed level. If the overview has no partner receiving data yet the detailed view sends data to an external provider, update the scope or explicitly explain the addition.

More detailed diagrams do not automatically mean more accurate ones. Split when splitting clarifies data, boundaries, responsibilities, or protection requirements. There is no need to draw every function in source code.

## 6. Writing Profiles for Critical Flows

Arrows on a diagram rarely have space for security conditions. For flows crossing trust boundaries or carrying sensitive data, create detailed profiles.

### 6.1. Data Flow Profile Template

| Attribute | Content to Record |
| --- | --- |
| ID and name | Stable identifier matching diagram and catalog |
| Purpose | What the business needs this data for |
| Source and destination | Sending/receiving components, environments, and accountable parties |
| Principals | Business initiator, sending/receiving technical identities, permission scope |
| Content | Data fields, format, meaningful size or volume |
| Sensitivity | Personal data, business data, auth secrets, or configurations needing protection |
| Scope basis | How tenant, resource, and permitted operations are determined |
| Boundaries | Points where trust level, permissions, operator, or storage zone change |
| Transmission | Chosen protocol, authentication mechanism, and transit protection |
| Processing and retention | Transformations, caches, temporary files, lifetimes, and spawned copies |
| Errors and retries | Timeouts, resends, duplicates, error queues, malformed data |
| Linked requirements | Protection obligations derived from the flow's risks |
| Verification | Evidence needed to confirm the description and requirements |
| Unknowns | Assumptions, confirmers, and impact if assumptions prove false |

Do not write real secret values into profiles. Schema examples should use dummy data and describe secret types rather than copying live tokens.

### 6.2. Illustrative Profile for F03: Queue Delivering Job to Worker

**Purpose:** hand off an accepted export request to a background job.

**Source and destination:** queue D1 delivers message to worker P2. Operations must confirm which identities may write, read, and administer the queue.

**Principals:** member is the business requester; worker uses a service identity for processing. The worker's technical permissions do not replace the requester's business permissions.

**Expected payload:**

~~~json
{
  "jobId": "job-example-01",
  "tenantId": "tenant-example-a",
  "requesterId": "user-example-07",
  "filterRef": "filter-example-02",
  "schemaVersion": 1,
  "correlationId": "corr-example-09"
}
~~~

All fields are dummy data. The message carries only needed references, not full invoices or user access tokens in this illustrative design.

Omitting full invoices reduces data stored in the queue, yet does not eliminate risk. Identifiers can still disclose information, and messages can still be forged or replayed.

**Basis for determining permissions:** worker reconciles the job with an authoritative record in the system. Do not merely read a tenant field from the message and treat it as proof permitting access. Cross-check principal, tenant, filters, and permission policy at the specified milestones.

**Example policy assumptions:** export permissions are checked at request intake, when the worker starts processing, and when the user downloads the file. Rules for permissions revoked while the worker is running must be clarified separately; do not assume those three checkpoints automatically cover all concurrent changes.

**Trust boundary:** from a stored-and-forwarded message into a process using a service identity to read data. This is where inputs could cause a broadly privileged component to act outside intended scope.

**Errors and retries:** if the queue mechanism can redeliver messages, the worker must handle them per the chosen job policy. Know whether duplicate files are created, results overwritten, or failed files retained. Malformed messages must be handled without leaking data via error messages.

**Copies:** messages can exist in the queue, redelivery copies, dead-letter queues, and observability tools. Define retention limits, who may read them, and disposal methods.

**Planned verification:** test valid jobs, messages with tampered tenant, nonexistent job references, revoked permissions, duplicate messages, and data-read failures. Inspect both the data the worker reads and the actual file produced.

Seeing only that the worker “processed the message successfully” does not prove it read the right data.

## 7. Finding Commonly Overlooked Flows

### 7.1. Logs, Traces, and Diagnostic Data

Add at least:

| ID | Source → Destination | Content to Survey |
| --- | --- | --- |
| L01 | API → log/audit system | Principal, operation, resource, outcome, correlation ID |
| L02 | Worker → log/audit system | Job, processing scope, errors, completion status |
| L03 | Log system → query tools or support | Fields displayed, downloaded, or shared |

Logs are a data destination, not just a side utility in code. Data may continue copying into search stores, long-term archives, or support reports.

Ask:

- Are headers, tokens, query parameters, or full request bodies logged?
- Do exceptions contain invoice records or file contents?
- Do middleware and error-capture tools have separate filtering rules?
- Do personnel viewing logs have permission to view corresponding business data?
- Do log-shipping buffers store data on disk?

### 7.2. Temporary Files, Caches, and Downloaded Results

Workers may write files to disk before uploading to the export store. Temporary files are a data store requiring modeling if they hold sensitive data.

Check files remaining on success, on job error, or when processes are killed. Read permissions on temporary directories and cleanup mechanisms should not be overlooked merely because files are called “temporary.”

Caches may hold invoice content, job metadata, or permissions. Know whether cache keys distinguish tenants, how long stale data persists, and how permission revocation takes effect.

Files downloaded to a user's device are another copy. Blocking downloads on the server or deleting exports does not delete copies the user already saved. If business requires post-download controls, assess feasibility and explicitly document limits.

### 7.3. Retries, Dead-Letter Queues, and Manual Handling Channels

Failure paths can create additional copies:

- Message copies in dead-letter queues.
- Request payloads inside incident trackers.
- Incomplete files in temporary storage.
- Duplicate exports when jobs are re-run.
- Data downloaded by operations personnel for analysis.

A happy-path flow does not represent these flows. Describe who can view failed data, who can re-run jobs, and whether the requester's permissions are re-evaluated.

### 7.4. Permission and Identity Management

Add administrative flows such as:

- Administrator sends grant or revoke permission request to API.
- API writes changes to permission store.
- Changes propagate to caches or authorization decision points.
- Outcome is returned to administrator and recorded in audit.

In a separate authentication model, survey issuing, rotating, and revoking sessions, step-up authentication, and account recovery. For each flow, identify whether credentials pass through the invoice service or only through the identity provider.

Do not draw passwords passing through the application if the real mechanism does not do so. Likewise, do not overlook session data merely because passwords are handled externally.

### 7.5. Backups and Recovery

For invoice and permission data, represent at least:

| ID | Source → Destination | Data |
| --- | --- | --- |
| B01 | Data store → backup process | Selected data with required metadata |
| B02 | Backup process → backup store | Backups and point-in-time recovery info |
| B03 | Backup store → recovery process | Data used for a restore |
| B04 | Recovery process → serving data store | Restored and verified data |

Separating the process from the backup store clarifies who reads, transforms, writes, and verifies data.

Ask further: are exports backed up; are needed keys available during recovery; into which environment is data restored; who may trigger the procedure; and how are permissions revoked after the backup point handled?

Do not reopen sensitive business operations merely because data became readable. Permission state and post-recovery protection conditions must also be trustworthy.

## 8. Tracking Data Lifecycle Across Flows

A flow catalog shows movement; data lifecycle shows how long data persists and in what forms.

For an invoice export, one can track:

| Stage | Location or Data Form | Question to Answer |
| --- | --- | --- |
| Intake | Filters and job details | Does the entire input need to be persisted? |
| Queued | Message in queue | How do messages expire, who may read them? |
| Processing | Data in memory or temp files | When a job is halted, which copies remain? |
| Result storage | File and metadata in export store | How are tenant, principal, and expiration attached? |
| Usage | Content sent via API or downloaded to device | When are permissions checked, are there intermediate caches? |
| Diagnostics | Logs and job traces | Do they contain contents or secrets? |
| Expiration | File no longer permitted for download | Do access blocking and physical deletion occur at the same time? |
| Deletion or policy retention | Current copy, old versions, backups | What is the deletion scope, which copies remain retained and why? |

**No longer accessible** and **removed from every in-scope copy** are two different things. A system may block downloads immediately upon expiration while purging files later. If a store supports versioning, deleting the current copy may not remove prior versions.

Retention policies must define scope for primary data, exports, logs, and backups. Do not assume all copies share the same retention period or can all be deleted simultaneously.

Also track derived data. A file containing only customer IDs might still link back to specific people via other data. Changing formats or dropping a few columns is insufficient to conclude data no longer needs protection.

## 9. From Data Flows to Risks, Requirements, and Tests

Data flows show where to ask questions; they do not by themselves prove a flow has a vulnerability. Distinguish:

1. **What is described:** which components data passes through.
2. **Threat scenarios:** what could expose, corrupt, or make data unavailable.
3. **Confirmed weaknesses:** where existing mechanisms are actually missing or flawed.
4. **Requirements:** how the system must protect data.
5. **Evidence:** which observations suffice to verify that obligation.

For example, a worker using a broad service identity is a factor to analyze. Unauthorized access cannot yet be concluded if a proper scope-limiting mechanism exists and is verified.

### 9.1. Illustrative Conversion Table

| Flow | Risk to Examine | Protection Requirement | Verification Method |
| --- | --- | --- | --- |
| F01, A01, A02 | Client swaps resource ID or tenant to read unauthorized data | SR-DF-01: verify identity and check permissions on target resource server-side | Use tenant A account to call tenant B resources directly; compare with valid access |
| F02–F05 | Message causes worker to read out-of-scope data | SR-DF-02: reconcile job against authoritative data and restrict queries per permission policy | Tamper fields in message, test revoked permissions; inspect data read and file generated |
| F06–F10 | Accessing another's export or downloading after losing permissions | SR-DF-03: check permissions on export before streaming content per policy checkpoints | Swap job ID, tenant, file reference; reuse old session post-revocation |
| L01–L03 | Secrets or business contents exposed via logs | SR-DF-04: log only permitted fields, excluding tokens and prohibited contents | Use dummy data with canary markers; inspect error branches and all log destinations |
| F06 and related copies | File remains downloadable or retained past expiration | SR-DF-05: block downloads at expiration and clean up copies within specified limit | Test downloads on both sides of expiration boundary; inspect state of in-scope copies |
| B01–B04 | Recovery lacks data or reopens revoked permissions | SR-DF-06: verify data, configurations, and permission states before reopening sensitive business | Run recovery drill, reconcile data, and test accounts revoked post-backup |

IDs are lesson examples. When used in a project, fully define scope and acceptance criteria for each requirement.

### 9.2. Writing a Requirement with Clear Measurement Boundaries

Suppose the business owner chose an illustrative policy: exports are downloadable for 24 hours, after which they must be blocked; cleanup of copies within the export store completes within at most one additional hour.

One can write:

> **SR-DF-05:** Each export shall have an expiration timestamp equal to successful creation time plus 24 hours. Any download request initiated at or after the expiration timestamp shall be denied before streaming content. Within at most one hour of the expiration boundary, the system shall remove the file and versions within the defined export store scope. Temporary files and backups are managed under separate policies linked in the flow profile.

These values are **learning assumptions**, not default recommendations.

The verification plan must identify time sources, allowed clock skew, download endpoints, and version scope. Clarify whether a download request started before expiration may finish or must abort. If the design cannot delete a certain copy type within the limit, document the gap and address the requirement accordingly.

This example shows a requirement should bind both read flows and retention lifecycles. Testing solely that the UI hid the download button does not prove the requirement is met.

### 9.3. Do Not Pick Mechanisms Before Understanding Obligations

“Encrypt everything” does not answer:

- Who is permitted to receive data after decryption?
- Which components have permission to use keys?
- Is data exported for the rightful tenant?
- Are copies in logs or temporary files within protection scope?
- Will keys remain usable during recovery?

Similarly, “put everything inside the internal network” does not replace identifying identities, permissions, and permitted data across each flow.

Data flows help choose where to apply mechanisms. Only after requirements exist does design explain which mechanisms satisfy them and which evidence proves it.

## 10. Validating the Model Against Reality

A model may reflect intended design, running implementation, or a future option. State explicitly which one is being described.

In a real project, cross-check the model against:

- Business flows and API contracts.
- Service, queue, and data store permission configurations.
- Actual data read/write paths in implementation.
- Logging configurations, error-capture tools, and backup mechanisms.
- Telemetry observed from a test request.
- Confirmations from operators or dependency owners.

Evidence collection must avoid copying unnecessary secrets and real data into documentation. Use test requests with dummy data, correlation IDs, and redacted observations.

### 10.1. Walking One Scenario End to End

For the export feature, trace one job:

1. Which fields does the API accept and how does it determine the requester?
2. Where is the job persisted before dispatch?
3. Which fields does the message contain?
4. Where does the worker obtain permissions and filters?
5. Where is data read, transformed, and stored?
6. How does job status link to the file?
7. Which authorization check point does the downloader pass through?
8. Where do logs, temporary files, and error messages remain?
9. After expiration or permission revocation, how do access paths change?

Also execute failure scenarios, because the happy path does not reveal every copy. For example, halting the worker after writing a file yet before updating status may leave an untracked file exposed.

### 10.2. Signs a Model Is Incomplete

| Sign | Possible Gap |
| --- | --- |
| A party receives data yet has no outbound flow | Missing integration or sharing path |
| Every arrow is labeled “request/response” | Contents and sensitivity not yet identified |
| Worker has broad permissions yet lacks business context | Unclear how tenant and requester are bounded |
| Logs exist yet no principal reads logs | Missed path where data leaves observability system |
| Backups exist yet no recovery flow | Unexamined who restores, where, and resulting permissions |
| Files exist without expiration or cleanup process | Overlooked data lifecycle |
| Diagram shows only UI-called APIs | May miss internal endpoints or direct call paths |
| Merging request and response into one unannotated arrow | May miss sensitive data appearing in only one direction |
| All components in one box treated as trusted | Overlooked internal permission or tenant boundaries |

These signs are questions to investigate, not proof by themselves that the system has vulnerabilities.

## 11. Maintaining Data Flows as the System Changes

Models need review when:

- Adding APIs, background jobs, export channels, or providers.
- Adding sensitive fields to data or messages.
- Changing service identities and permission scopes.
- Switching from API downloads to direct store downloads.
- Adding caches, observability tools, or dead-letter queues.
- Changing retention periods, backup methods, or recovery environments.
- Routing data to new operations teams or recipients.

A small UX change can create new data paths. For instance, “send download link via notification” adds a place storing the link and adds a recipient; if the link grants bearer access, protection mechanisms must be re-analyzed.

A sufficient output package to continue security specification should include:

- Clearly documented scope, assets, owners, and assumptions.
- Diagrams showing components, data flows, and critical boundaries.
- A flow catalog matching the diagrams.
- Detailed profiles for sensitive flows or flows crossing trust boundaries.
- A list of copies, storage points, and data lifecycles.
- Open questions with owners responsible for confirmation.
- Traceability links from flows to risks, requirements, and verification methods.

A model is useful when a reader can trace the path of a data type, explain who can act on it at each point, and know what must be verified before accepting the design.
