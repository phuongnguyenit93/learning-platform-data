# Integrated Practice: Creating a Data Flow Diagram for Security Requirements

## 1. Objectives and Deliverables

A **Data Flow Diagram**, abbreviated DFD, describes where data originates, through which processes it passes, where it is stored, and to whom it is transferred. In security requirements engineering, a DFD helps identify assets, trust boundaries, identities, and points where data can be read, modified, or disclosed.

A diagram of server icons and arrows is insufficient if you do not know what data the arrows carry. Conversely, a DFD need not show individual code classes or network packets to be useful. The level of detail must suffice to ask questions and write verifiable requirements.

This practice exercise requires creating:

1. A scope statement, assumptions, and unconfirmed questions.
2. A context diagram for the entire system under consideration.
3. A decomposition diagram for a risky business flow.
4. A component catalog, flow dictionary, and data stores list.
5. Trust boundaries and authoritative sources for critical decisions.
6. Authentication, authorization, data, audit, and recovery requirements derived from the model.
7. Links to acceptance criteria and verification evidence.

Learners should draw an initial draft before comparing with the sample section. Names, identifiers, and durations in the exercise are assumptions for practice, not default configurations or protection levels for every system.

## 2. Problem Statement: Multi-Organization Learner Report Export

### 2.1. Valid Business Flow

The platform serves independent organizations. Authorized users request learner report exports. The API verifies identity, checks permissions, and creates a job. A queue delivers the message to a worker; the worker reads data and writes a file in the results store. The requester views status and downloads through a content-delivery gateway.

Each report belongs to only one organization. A user may belong to multiple organizations with different permissions. Within the exercise scope, only the original requester, while still holding sufficient export permissions for the report scope, may view status and download results.

### 2.2. Architectural Assumptions of the Sample

- The identity service is an external system outside the application scope. In the illustrative design, the API and download gateway call the service to verify caller-submitted credentials.
- Business permission sources and ownership relationships reside in the application data store. The identity service verifies identity; it does not replace permission sources on reports.
- The worker uses its own technical identity while maintaining linkage to the initiator and job scope. It must not treat technical read privileges as business permissions for arbitrary requests.
- The results store provides no public download paths or direct-access URLs to browsers. All content delivery in the sample goes through the download gateway.
- Storage encryption is provided by the data-store platform. The application does not call a key service to decrypt individual files in this sample; key management is a dependency to clarify in storage and recovery views.
- A dedicated audit receiver persists events in an audit store. Sensitive operations need to know whether events were durably recorded per specifications to be defined.

These are exercise assumptions, not conclusions about an operating system. If a real architecture uses local token verification, direct URLs, or application-level encryption, update the model and related flows.

### 2.3. Data and States to Protect

Reports contain learner IDs, display names, contact details, and learning progress, assumed to be sensitive data. There are also identity credentials, export permissions, job IDs, organization relationships, temporary files, configurations, and audit data.

The primary scope begins at the export request, covering background processing, result publication, and content delivery. Audit lifecycles, data deletion, and recovery are represented in supplementary views. Do not omit them simply because they are not on the path where users click a download button.

## 3. Using DFD Elements Properly

| Element | Meaning | Examples in the exercise | Mistakes to avoid |
| --- | --- | --- | --- |
| External entity | Source or sink outside the modeled system | User browser, identity service | Assuming out-of-scope means no analysis needed |
| Process | Transforms, checks, or orchestrates data | Export API, worker, download gateway, audit receiver | Listing server names without knowing what they do |
| Data store | Place where data rests for later use | Business store, queue, file store, audit store | Omitting security-relevant caches and temporary files |
| Data flow | A dataset moving in a defined direction | Job message, report record, verification result | Naming by control actions without stating data |
| Trust boundary | Point where privilege, administrative owner, or trust assumptions change | Browser to service, service to shared store | Conflating completely with a network diagram |

### 3.1. DFDs Differ from Sequence Diagrams

DFD arrows represent data, not execution order. Reading left to right does not prove the API checked permissions before creating a job. That order requires requirements and may need supplementary sequence or state diagrams.

A call and its returned result are two data directions. In detailed diagrams, separate them to see where sensitive data flows back. If grouping messages for diagram readability, the dictionary must specify the content and direction of each part.

### 3.2. Logical Models Are Not Tied to One Machine or Tool

One process may run on multiple nodes; multiple processes may share infrastructure. A queue is a message store in the logical model even if its runtime platform has multiple internal components.

Deployment diagrams may add network zones, platform accounts, and protocols. The DFD must still preserve data and permission relationships when deployment technologies change.

### 3.3. Checking Connection Rules

Data moving between an external entity and a store usually needs to pass through a process that actually receives or serves the data. If users download directly from storage, the model must depict the storage's content-serving interface as a relevant process or service along with its permission mechanism, rather than omitting that path from the diagram.

When two stores exchange data, identify which copy or sync process performs it and under which identity. A "backup" arrow without a clear principal or data description makes deriving security requirements difficult.

## 4. Step 1: Lock Scope and Draw Context Diagram

### 4.1. State Level Conventions Clearly

In this exercise, the context diagram has a single process representing the entire function under review; the Level 1 diagram decomposes that function. Level names may vary across teams. Record the convention rather than debating terminology when the structure is clear.

At the context level, internal stores are not external entities. The external identity service still appears because its exchanges affect authentication decisions.

```mermaid
flowchart LR
    E1["E1 - User browser"]
    S(("S - Report export function"))
    E2["E2 - Identity service"]
    E1 -->|C01: request and identity credentials| S
    S -->|C02: status, content, or error| E1
    S -->|C03: identity verification request| E2
    E2 -->|C04: verification result| S
```

### 4.2. Preserve Balance When Decomposing

Flows crossing the boundary of the parent diagram must appear equivalently in child diagrams, possibly split finer. In this exercise:

- C01 decomposes into job create/view requests and download requests.
- C02 decomposes into job responses and download content responses.
- C03, C04 decompose into verification exchanges from the API and from the download gateway.

If adding an external partner at Level 1 missing from the context diagram, update the context or explain it as an expanded view. Do not lose data paths simply by splitting diagrams across pages.

## 5. Step 2: Decompose the Main Flow

### 5.1. Component Catalog

| ID | Component | Responsibilities and related data |
| --- | --- | --- |
| P1 | Job API | Receives requests, verifies identity, checks permissions, manages jobs and status |
| P2 | Report worker | Receives jobs, checks execution conditions, reads right data, generates results |
| P3 | Download gateway | Verifies caller, current permissions, and report relationship before serving content |
| P4 | Audit receiver | Validates events, persists durably, and returns ingestion status |
| D1 | Business store | Learner data, permission sources, org relationships, jobs, and report metadata |
| D2 | Queue | Pending job messages and managed retry metadata |
| D3 | Results store | Report files and metadata required for access and lifecycle |
| D4 | Audit store | Sensitive events, sources, timestamps, and investigation references |

P4 and D4 are shown in the audit view so the main diagram stays readable. Temporary files inside P2 and data backups are declared in subsequent sections; they are not treated as non-existent merely because they are not drawn as separate stores in this diagram.

### 5.2. Level 1 Diagram for Creating and Downloading Reports

```mermaid
flowchart LR
    E1["E1 - Browser"]
    E2["E2 - Identity service"]
    subgraph APP["Application processing zone"]
        P1(("P1 - Job API"))
        P2(("P2 - Worker"))
        P3(("P3 - Download gateway"))
    end
    subgraph DATA["Managed data services"]
        D1[("D1 - Business store")]
        D2[("D2 - Queue")]
        D3[("D3 - Results store")]
    end
    E1 -->|F01| P1
    P1 -->|F02| E1
    P1 -->|F03| E2
    E2 -->|F04| P1
    P1 -->|F05| D1
    D1 -->|F06| P1
    P1 -->|F07| D2
    D2 -->|F08| P2
    P2 -->|F09| D1
    D1 -->|F10| P2
    P2 -->|F11| D3
    D3 -->|F12| P2
    E1 -->|F13| P3
    P3 -->|F14| E2
    E2 -->|F15| P3
    P3 -->|F16| D1
    D1 -->|F17| P3
    P3 -->|F18| D3
    D3 -->|F19| P3
    P3 -->|F20| E1
```

The DATA zone is only a layout grouping. It does not assert that D1, D2, and D3 share accounts, permissions, or administrative boundaries. Each service still requires its own access identities and policies.

F-codes keep the diagram compact; meanings reside in the mandatory accompanying dictionary. If splitting F05 or F09 into detailed reads and writes, update links in the diagram and dependent requirements.

## 6. Step 3: Build the Flow and Data Dictionary

### 6.1. Main Flows

| Flow | Source → destination | Content and meaning |
| --- | --- | --- |
| F01 | E1 → P1 | Request to create or view job, identity credentials, caller-proposed org or job ID |
| F02 | P1 → E1 | Creation result, viewable status, or contracted error; not file content |
| F03 | P1 → E2 | Credential verification request via allowed interface, with P1's technical identity |
| F04 | E2 → P1 | Verification result and identity context; not itself an export-permission decision |
| F05 | P1 → D1 | Queries for membership, permissions, resource relationships, and valid job-state writes |
| F06 | D1 → P1 | Relationships, permissions, job metadata, and write results within query scope |
| F07 | P1 → D2 | Job message bound with requester, organization, data scope, and job ID |
| F08 | D2 → P2 | Delivered message and processing metadata, potentially including retries; do not assume exactly-once |
| F09 | P2 → D1 | Permission query at needed time, data query, and status/metadata update commands |
| F10 | D1 → P2 | Selected learner data, permission context, and access or write results |
| F11 | P2 → D3 | Report content and storage metadata per job scope |
| F12 | D3 → P2 | Write result, reference, and object version; not a self-authorizing public URL |
| F13 | E1 → P3 | Download request, report ID, and identity credentials |
| F14 | P3 → E2 | Identity verification request for the download path |
| F15 | E2 → P3 | Policy-compliant verification result; business permissions still need F16, F17 |
| F16 | P3 → D1 | Queries for original requester, owning organization, report status, and current permissions |
| F17 | D1 → P3 | Metadata and decision inputs to establish permitted scope |
| F18 | P3 → D3 | Request to read exact object and version per system-managed relationships |
| F19 | D3 → P3 | File content or error; may be plaintext at application layer despite encryption at rest |
| F20 | P3 → E1 | Permitted content or error without disclosing out-of-scope data |

F07 contains no passwords, user tokens, or full learner datasets just to save the worker from re-querying. If the design requires a dedicated delegation credential, describe its lifecycle, scope, verification, and revocation; do not treat a plain message field as trustworthy proof.

F09 and F10 include publication state. D3 successfully writing a file does not automatically allow marking a report ready: permission and audit conditions must still be enforced per requirements.

### 6.2. Stored Data and Copies

| Location | Notable data | Questions to record in the model |
| --- | --- | --- |
| D1 | Learner data, permissions, jobs, ownership relations | Who reads, edits, deletes; can permission history and state be reconciled? |
| D2 | Job scope, requester, retry metadata | Expiration, duplicate handling, dead-letter queue, and message read permissions? |
| D3 | Export results, version references | Any direct path bypassing P3; who can alter content or metadata? |
| D4 | Events, principals, resource links | Any out-of-purpose secrets or personal data; who can edit and export? |
| P2 temporary files | In-progress or intermediate download data | Where stored, cleaned on failure, readable by other processes? |
| Caches or read replicas if any | Permissions, metadata, or data | Which attributes affect decisions, staleness limits, and revocation? |
| Recovery backups | Data, config, metadata, and key dependencies | Can current permissions be restored accurately; could a backup contain malicious changes? |

In an actual submission, do not use "if any" to hide a component known to exist. Verify existence, assign an owner, and update the diagram before finalizing evaluations dependent on that answer.

## 7. Step 4: Add Audit, Errors, and Recovery

### 7.1. Audit View of the Same System

The diagram below decomposes internal audit parts omitted from the main flow drawing. P1, P2, and P3 keep their IDs. This is not a sequence diagram showing ordering; commitments to publish data only after durable audit writes require separate requirements.

```mermaid
flowchart LR
    P1(("P1 - Job API"))
    P2(("P2 - Worker"))
    P3(("P3 - Download gateway"))
    subgraph OBS["Audit ingestion and preservation domain"]
        P4(("P4 - Audit receiver"))
        D4[("D4 - Audit store")]
    end
    P1 -->|A01| P4
    P2 -->|A02| P4
    P3 -->|A03| P4
    P4 -->|A04| D4
    D4 -->|A05| P4
    P4 -->|A06| P1
    P4 -->|A07| P2
    P4 -->|A08| P3
```

| Flow | Content to describe |
| --- | --- |
| A01, A02, A03 | Events from each process: initiating principal, executing identity, organization, resource, action, outcome, and correlation ID |
| A04 | Accepted events with source and ingestion metadata for durable storage |
| A05 | Write result or error; non-durable buffers do not count as satisfied if durable writes are required |
| A06, A07, A08 | Ingestion status correlatable to each process's exact event, or error and timeout |

Do not write report contents, passwords, tokens, or capability-bearing URLs into events. D4 is an asset to protect, not a place permitted to hold everything for investigative convenience.

If events are accepted asynchronously, clarify which acknowledgment satisfies the commitment. If using a durable queue instead of writing directly to D4, include that queue in the model and distinguish durable recording from searchability.

### 7.2. Recovery View

Add P5 as the platform-managed backup and recovery process, and D5 as the backup store. They are within the internal scope of the sample system, with their own boundaries and identities. Not every arrow below is an application-invoked copy; this is a logical model of platform capabilities that must be provided.

| Flow | Source → destination | Data and purpose |
| --- | --- | --- |
| B01 | D1 → P5 | Data, metadata, and states capturable per chosen backup mechanism |
| B02 | D3 → P5 | Content, versions, or references preserved per backup policy |
| B03 | P5 → D5 | Backup packages and info needed to verify and identify recovery points |
| B04 | D5 → P5 | Selected backup for authorized drills or recovery |
| B05 | P5 → D1 | Data and configs restored per current-permission reconciliation rules |
| B06 | P5 → D3 | Objects, metadata, or references restored before allowing content delivery |

B01 and B02 do not automatically promise point-in-time consistency across all backups. Define how recovery points of job data, metadata, and files are coordinated. If D1 says a report is ready while D3 lacks the right version, the function must handle it per requirements rather than returning a different file under the same ID.

D4 has its own retention, integrity, and recovery policy. If the architecture uses P5 to back up D4, add corresponding flows; the sample does not assume B01 or B02 covers audit.

Platform-managed key dependencies must be documented in the profiles of D1, D3, and D5: managing party, usage permissions, versions to retain, and recoverability. If keys are retrieved via a separate service by P5, add that entity or process, requests, and actual results to this view. Do not draw encrypted data while ignoring valid decryption conditions.

### 7.3. Error Flows Also Carry Data

Error messages may contain filenames, organization IDs, query content, or input data. F02, F12, F19, F20, and audit response flows must be described for failures as well.

Cases to examine include unavailable permission source, file write succeeds while metadata write fails, audit timeout, redelivered messages, and store data changing between check and use. Know which resources are created, published, retained, or cleaned up.

You need not draw a separate arrow for every error type if flow groups have complete contracts. However, error responses must have clear recipients and allowed data, not be omitted from security analysis.

## 8. Step 5: Mark Trust Boundaries

### 8.1. Boundary Catalog

| ID | Boundary | Change in trust assumptions | Related flows |
| --- | --- | --- | --- |
| TB-01 | Browser ↔ application | Caller-proposed data and IDs need verification; responses may disclose data | F01, F02, F13, F20 |
| TB-02 | Application ↔ identity service | Depends on technical identity, partner, and meaning of verification results | F03, F04, F14, F15 |
| TB-03 | Processes ↔ business store | Read/write permissions and sources of ownership relationships and business permissions | F05, F06, F09, F10, F16, F17 |
| TB-04 | API ↔ queue ↔ worker | Shift from interactive request to async processing; permissions may change in between | F07, F08 |
| TB-05 | Worker, download gateway ↔ results store | Data-serving technical identity, object versions, and publication rights | F11, F12, F18, F19 |
| TB-06 | Application ↔ audit domain | Event-emission permissions differ from evidence read or admin permissions | A01–A08 |
| TB-07 | Operational data ↔ backup domain | Backup, delete, recovery permissions and historical state differ from current state | B01–B06 |
| TB-L | Between organization datasets | Logical permission boundary even within the same process, table, or store | Flows carrying organizations, data queries, and report results |

TB-L is not necessarily a network line or separate box. It must appear in attributes and access conditions. Systems on the same internal network still have multiple permission boundaries.

One flow may cross multiple boundaries, and one zone may contain varying permission levels. Do not infer that everything inside one Mermaid subgraph can trust everything else.

### 8.2. Questions at Every Boundary Crossing

For each flow, answer:

1. Who is the initiator and which identity executes the transaction?
2. Which source is authorized to assert identity, organization, owner, and permissions?
3. How can the receiver verify that information?
4. Is the data sensitive, or can it be altered, replayed, or routed to the wrong object?
5. Does the receiver hold higher privileges than the requester?
6. Can permissions, time, or state change between check and use?
7. On failure, does the system deny, retry, retain data, or publish results?
8. What evidence confirms the decision, and do logs create an extra data-leakage path?

This step forms the basis for requirements; it is not proof that the implementation checks them properly.

## 9. Step 6: Derive Concrete Security Requirements

### 9.1. From Arrows to Commitments

Do not slap an "HTTPS" label onto every arrow and consider the analysis done. Transport protection addresses part of transit risk; it does not verify the right organization, revocation deadlines, or overly broad worker permissions.

| ID | Illustrative requirement | Flows or objects | Key verification criteria |
| --- | --- | --- | --- |
| SR-DFD-01 | P1 and P3 must verify identity per policy, matching partner and context; missing valid credentials yield no data | F01, F03, F04, F13, F14, F15 | Test valid, invalid, missing credentials, and service errors; do not test UI alone |
| SR-DFD-02 | Permissions rely on system-managed owning org and resource relations, not caller-asserted IDs alone | F05, F06, F09, F10, F16, F17 | User A referencing real resources of B must be denied, including status API |
| SR-DFD-03 | Job messages must bind requester, org, and scope; worker evaluates execution conditions against current permissions | F07–F10 | Scope tampering, redelivery, and revocation while queued produce no out-of-scope processing |
| SR-DFD-04 | Only the initiator still holding sufficient permissions may view or download; all delivery points reflect active revocation within finalized limits | F02, F13, F16–F20 | Test other users in same org, stale sessions, and requests past effective deadline |
| SR-DFD-05 | Reports, temp files, and backups must satisfy storage and transit protection policies; out-of-scope identities read no plaintext | D1–D5 and temporary data | Check permissions, configs, temp write paths, and post-recovery data |
| SR-DFD-06 | Sensitive operations must produce events correlating principal, org, resource, outcome, and time; no secrets or report contents logged | A01–A08, D4 | Trace create, process, delivery, and denial chains across layers |
| SR-DFD-07 | Do not publish results or serve content before mandatory audit is durably recorded per contract | P1–P4, F02, F20 | Lost or timed-out audit path produces no false success or unauthorized published files |
| SR-DFD-08 | Errors and denied requests create no jobs, downloadable files, or out-of-contract permission changes; temp data obeys lifecycle | F02, F07, F11, F12, F19, F20 | Observe stores, queues, and metadata; do not inspect response codes alone |
| SR-DFD-09 | Recovery preserves data relations, file versions, and current permissions; old permissions are not reactivated | B01–B06, D1, D3, D5 | Drill pre-revocation backups, missing file versions, and key dependencies |

Rows are summaries that must be expanded into full requirement records. Retain IDs, sources, scope, owners, failure behavior, and proper acceptance criteria. Do not use a tool name as the sole content of a requirement.

### 9.2. Example Revocation-Limit Specification

Suppose the business chooses a 60-second limit for new download requests. A detailed requirement may read:

```text
When a permission revocation is successfully recorded at the authoritative source at T0,
all in-scope content-delivery points must reject new download requests from the
no-longer-authorized principal starting at T0 + 60 seconds.

Scope includes paths issued prior to T0, caches, and related download endpoints.
If valid permission conditions cannot be verified, deny per policy.

Handling of active in-flight streams requires a separate requirement if interruption is needed.
Already-downloaded data cannot be revoked merely via server-side permission changes.
```

Before the deadline, the system may reject early; do not write tests requiring access to stay allowed until second 59. If the architecture has a direct download path, add it to the DFD and evaluate limits on that path. Do not keep old diagrams to avoid seeing design violations.

### 9.3. Worker Permissions and Stale Jobs

Suppose P1 created a valid job, then the requester lost permissions before P2 read data. Timing rules must be explicit: P2 must use current execution conditions compatible with permission-change limits rather than trusting creation-time results alone.

Before publication and at P3, continue checking required conditions. An already-created file does not mean anyone knowing its reference may receive it.

If a permission cache exists, add its location, cache-key scope, and refresh path to the model in sufficient detail. A cache keyed only on resource while omitting organization or principal can allow two individually valid flows to combine into data disclosure.

## 10. Step 7: Validate the Model with Scenarios and Evidence

### 10.1. Walk the Happy Path Then Test Unauthorized Paths

A review session should trace the full flow: F01 through job persistence, F07, F08, data read, result creation, metadata update, then F13 through F20. At each step, state what data is used and who controls it.

Then test variants:

- User A swaps organization or report ID to B.
- Another user in the same organization but not the initiator views status or downloads.
- Permissions are revoked while the message is queued or after the file is created.
- Messages are redelivered, jobs retry, or metadata mismatches the object.
- Store write succeeds but API or worker stops responding.
- Audit fails to acknowledge, permission data is unreachable, or temp files are not cleaned up.
- An old backup is restored after permissions were revoked.

DFDs help uncover these questions; they do not enforce them. Ordering, transactional, and state rules must be verified in the corresponding design or implementation.

### 10.2. Verification Matrix

| Case | Condition | Evidence to collect |
| --- | --- | --- |
| TC-DFD-01 | Authorized user creates and downloads report | Chain of job ID, initiator, right-org data, and correlated audit |
| TC-DFD-02 | Existing resource belonging to another organization | Denial at enforcement point; no out-of-scope content or metadata returned |
| TC-DFD-03 | Message mismatches registered job, org, or scope | Worker does not read out of scope; state and side effects match spec |
| TC-DFD-04 | Permission revocation while queued and after file creation | Permission-source timestamp and each enforcement point's result per finalized limit |
| TC-DFD-05 | Redelivery of same message after lost response | Does not publish wrong resource or create effects beyond retry rules |
| TC-DFD-06 | Audit failure before publication or content delivery | Ingestion result, job state, file store, and response do not contradict requirements |
| TC-DFD-07 | Unauthorized identity calls store directly | Cannot read plaintext or obtain content through an unmodeled path |
| TC-DFD-08 | Restoring mismatched data/file versions and old permissions | Does not serve wrong files or revive permissions; explicitly records unmet recovery aspects |

Test data must distinguish organizations and include real out-of-scope resources. Sending a non-existent ID and receiving an error does not prove authorization is right.

### 10.3. Check the Correctness of the Diagram Itself

Verify whether:

1. All flows across the parent boundary are balanced in the decomposition.
2. Every arrow has a name or ID and a matching dictionary entry.
3. Return directions, sensitive data, and error branches are described.
4. Any process generates data without inputs or an identified source.
5. Any store is read directly by users while that path was omitted from the model.
6. Temporary data, caches, dead-letter queues, and backups have been verified to exist or not.
7. Boundaries are explained by permissions or trust levels rather than box positions on the canvas.
8. What is known from the system versus what is merely a design assumption.

Do not automatically treat every process without visible inputs as a product bug: the model may have omitted scheduled or admin inputs. Clarify instead of guessing.

## 11. Version Management and Traceability When Architecture Changes

### 11.1. Preserve Identifiers and Information Sources

Every diagram should include scope, version, review date, owner, basis, and a list of open assumptions. An "as-is" drawing requires appropriate evidence such as configs, interface docs, or authorized observation; a diagram inferred by a team is not yet a confirmed current state.

Keep E, P, D, and F IDs along with requirement links when technologies change. When splitting, merging, or removing elements, record replacement relationships. Do not reuse F18 for a completely different flow and leave old requirements pointing incorrectly.

### 11.2. Example Change: Adding a Direct Download URL

If P1 or P3 begins issuing direct URLs, add the URL data flowing to E1, the service process receiving the URL, and the content-return path from that service to E1. D3 is no longer merely a store read by P3 in the user-facing model.

Re-examine at least SR-DFD-02, SR-DFD-04, SR-DFD-05, and SR-DFD-06: how do permissions bind to the URL, revocation capability, returned data, actor identification, and audit change? URL lifetime must be evaluated within the overall revocation budget, not isolated from caches and propagation.

A supplementary sequence diagram can describe when the URL is issued and checked. It does not replace updating data paths on the DFD.

### 11.3. Traceability Chain to Maintain

```text
Risk: user A downloads B's data or continues downloading after revocation
  -> TB-01, TB-03, TB-05, and logical boundary TB-L
  -> F13, F16, F17, F18, F19, F20
  -> SR-DFD-02, SR-DFD-04
  -> Ownership relationships, permission source, and download gateway design
  -> TC-DFD-02, TC-DFD-04, TC-DFD-07
  -> Evidence by version, configuration, and scope
```

One requirement may relate to multiple flows. One flow may also require authentication, authorization, encryption, and audit simultaneously. Do not force every arrow into exactly one requirement if doing so loses meaning.

An approved diagram does not by itself prove source code or configuration enforces it properly. Report design status and implementation-verification status separately.

## 12. Submission Self-Evaluation Criteria

| Criterion group | Max points | Signs of a strong submission |
| --- | --- | --- |
| Scope and context | 15 | Clear externals, internals, assumptions, and level conventions |
| Components and flows | 25 | Clear processes, stores, bidirectional data, and per-flow meaning |
| Boundaries and trust sources | 20 | Separates identity, permissions, organizations, and technical privileges |
| Deriving requirements | 20 | Measurable commitments, failure behavior, and end-to-end scope |
| Verification and traceability | 15 | Test cases with evidence; does not confuse diagrams with implementation |
| Lifecycle and change | 5 | Considers audit, temporary data, recovery, and model updates |

Total points do not substitute for fixing core flaws. A neat diagram that omits a direct download path or assumes the worker can read everything still lacks sufficient security evaluation basis.

Group scores also do not equal percentage of risk eliminated. The rubric merely helps learners self-review submission quality.

## 13. Common Mistakes in Security DFDs

| Symptom | What is missed | How to fix |
| --- | --- | --- |
| Drawing servers and networks only | Unclear which data and permissions traverse | Attach processes, stores, flows, and data dictionary |
| Arrows labeled only "API" or "HTTPS" | Interface or protocol names omit content and permissions | State dataset, direction, and relevant identities |
| Using the diagram to assert check ordering | DFDs do not inherently show sequence | Add requirements, sequence diagrams, or state diagrams |
| Valid token means all flows allowed | Authentication confused with authorization | Separate identity source and resource permission source |
| Same network means same trust level | Omits administrative and privilege boundaries | Mark every change in permissions and managing principals |
| Tenant taken only from input | Caller can propose out-of-scope bounds | Use authoritative ownership relations and matching checks |
| Worker loses initiator linkage | Service privileges can mask business permissions | Keep link to principal, job, and permitted scope |
| Omitting data-return directions | Hides disclosure paths or data-bearing errors | Draw or describe responses with clear contents |
| Omitting temp files, dead-letter queues, backups | Data resting outside main path goes unprotected | Declare locations, lifecycles, permissions, and supplementary views |
| Encryption means no read permissions needed | Store may decrypt for an overly broad identity | Check both configuration and plaintext-serving permissions |
| Audit as a single one-way arrow | Unclear durability, errors, or acknowledgment | Model ingestion, storage, and outcomes per requirements |
| Recovery as file copying only | Lacks metadata, keys, and current permissions | Drill all conditions for valid reopening |
| Changing architecture while keeping old diagram | Requirements and tests point to obsolete paths | Assess impact, update versions, and evidence |

## 14. Practice Approach and Handover Conditions

### 14.1. Steps to Execute Yourself

1. Write the scope statement and list assumptions for the report export flow.
2. Draw a single-process context diagram, clearly noting inbound and outbound data.
3. Decompose into processes and stores; check balance with the context diagram.
4. Build the flow dictionary, separating identity, permission, organization, and payload data.
5. Add audit, errors, temporary data, backups, and recovery dependencies.
6. Mark trust boundaries, including logical boundaries between organizations.
7. Pick at least one wrong-identity scenario, one unauthorized scenario, and one state-change scenario.
8. Write measurable requirements with acceptance criteria for each scenario.
9. Link requirements to flows, enforcement points, verification methods, and planned evidence.
10. Change one assumption, such as adding direct downloads, and note what must be updated.

The exercise does not require accessing or testing a real system. If performing optional hands-on implementation, use permitted data and environments; state clearly what is an assumed model and what is confirmed observation.

### 14.2. Handover Checkpoints

- Scope, level conventions, and assumptions are clearly recorded.
- Context and decomposition diagrams balance across boundary data.
- Each process, store, and flow has a stable ID and concrete meaning.
- Sources and destinations exist for sensitive data, responses, and errors.
- Initiating identity, technical identity, permissions, and organization relations are distinguished.
- Trust boundaries reflect permissions and trust levels, not layout alone.
- Async flows, temporary data, audit, and recovery are not excluded from analysis.
- Properties such as transport, encryption, and key permissions have appropriate documentation places.
- Requirements have scope, authoritative sources, timing, and failure behavior.
- Acceptance criteria test valid, unauthorized, and changed-state paths.
- Traceability, owners, and conclusion-impacting open questions exist.
- Design and implementation verification are reported with separate statuses.

A useful DFD helps a team pinpoint where data can be created, read, altered, and disclosed, then turn each critical point into verifiable requirements. The value of the drawing lies in the protection decisions it clarifies, the missing paths it reveals, and its ability to stay updated as the system evolves.
