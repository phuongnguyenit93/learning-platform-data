# Data Flow Diagram

## 1. Lesson Objectives and Scope

A **Data Flow Diagram**, abbreviated **DFD**, is a diagram illustrating where data originates, which processing components it passes through, where it is stored, and to whom it is delivered. In threat modeling, DFDs help development teams visualize paths that data, identities, and permissions traverse so they can determine what might cause harm.

A security-focused DFD must answer:

- What data is sent, received, transformed, and stored?
- Which component verifies identity, authorization, and validity?
- Which flows cross boundaries where trust levels or control authority change?
- Beyond the primary business path, what upload, export, audit, admin, and recovery paths exist?
- From each data path, which security requirements and verification tests are needed?

In the **Threat modeling** chapter of the security requirements module, DFDs serve as input to turn security objectives into requirements for authentication, authorization, data protection, logging, and recovery.

After this lesson, you can build a clearly scoped DFD, read diagrams from a threat perspective, create data flow tables, and connect flows with architecture and test criteria.

The example in this lesson is a hypothetical design. Time and capacity limits are **illustrative values** requiring confirmation in real system contexts.

## 2. Core Elements of a DFD

### 2.1. Four Primary Element Types

| Element | Meaning | Example | Security Question |
| --- | --- | --- | --- |
| External entity | Person or system interacting with the modeled scope | Learner, identity provider | Why trust data or identity from this party? |
| Process | Function that receives, validates, transforms, or outputs data | Submission API, file-access service | Does it validate properly before using data? |
| Data store | Data retained for later use | Submission store, assignment database | Who can read, modify, delete, or recover? |
| Data flow | Data moving in a single direction | Submission content, permission decision, audit | Can data be forged, read, or misrouted? |

A "process" in a DFD is a logical unit of processing. It does not have to map one-to-one to an OS process, container, or separate microservice.

"External entities" are determined by diagram scope, not organizational ownership. An identity service within the same company is still an external entity if the modeled scope covers only the submission application.

A data store does not self-explain how access is granted. If the system uses a dedicated storage API, you may need to depict that API as a process and the backing store as a data store.

### 2.2. Trust Boundaries Provide Crucial Context

A **trust boundary** marks where assumptions about identity, permissions, data origin, or controlling party change.

Examples:

- From user device to API.
- From application to identity service.
- From application runtime account to backup admin domain.
- From system to an audit store managed by another team.
- Between data of two customer groups even when sharing one service.

This boundary is not merely a firewall or subnet. Two components on the same network can still belong to different privilege domains. Conversely, crossing two subnets does not prove differing trust levels.

### 2.3. Diagram Conventions Must Be Explained

Many DFD notations exist. In this lesson, diagrams use Mermaid with these conventions:

- Rectangles for entities or processes, distinguished by E or P prefixes.
- Cylinders for data stores, prefixed with D.
- One-way arrows for data flows, prefixed with F.
- Grouping frames to suggest control domains; a boundary table explains security meaning.

Mermaid syntax presents the diagram; it does not validate DFD correctness or prove controls exist at boundaries.

## 3. How DFDs Differ from Familiar Diagrams

| Diagram Type | Focus | What Not to Infer |
| --- | --- | --- |
| DFD | Content and movement paths of data | Does not fully show execution ordering |
| Sequence diagram | Message order in a scenario | Does not automatically cover every storage or export location |
| Flowchart | Processing steps and branching conditions | Does not inherently describe trust domains and data permissions |
| Deployment diagram | Which host, cluster, or network runs components | Deployment location does not explain flow content |
| Class diagram | Data types and relationships in code design | Insufficient to describe external access paths |

An arrow labeled "HTTPS call" only states the transport. A DFD must clarify whether it carries a token, submission body, resource ID, result, or audit event.

Arrows are not merely control paths. For example, "allow read" can represent permission-decision data, but avoid branching arrows that turn a DFD into a flowchart.

DFDs combine well with other diagrams. When needing to know whether authorization checks occur before or after file delivery, a sequence diagram or processing specification supplements what a DFD leaves implicit.

## 4. Choosing Scope and Granularity

### 4.1. Start from Business Objectives

Do not start by drawing every server. Pick the functions to protect, such as:

> Learners submit and read their own work; graders read assigned submissions; operators can recover from data loss.

Identify involved assets:

- Submission content and attachments.
- Identities, sessions, and verification data.
- Ownership, class, and assignment relationships.
- Audit and change evidence.
- Backups and information needed for recovery.

Then identify people and systems interacting with this scope.

### 4.2. Move from Context to Decomposition

You can organize into two levels:

1. **Context level:** treat the modeled system scope as a single process, listing inputs and outputs with external entities.
2. **Decomposed level:** split that process into processing functions and data stores sufficient for analysis.

Level numbering varies across teams; what matters is agreeing on conventions and maintaining consistency.

When decomposing, parent-level inputs and outputs must be accounted for at the child level. If a child level introduces a new provider or export path, update the parent scope or note it explicitly as an extension.

Never drop a data path just because it makes the diagram inconvenient.

### 4.3. Stop at Detail Sufficient for Security Questions

Split components when meaningful differences exist in:

- Identity or execution privileges.
- Accessible data.
- Administering party.
- Validation mechanisms.
- Storage location or recovery conditions.
- Ability to serve data directly to users.

You do not need a node for every function. Conversely, a single "backend" node is usually too broad if it hides public APIs, high-privilege workers, and secret stores.

### 4.4. Record Unknowns Rather Than Drawing Them as Confirmed

If you do not yet know whether a file download path passes through permission checks, mark it as a question to verify. Distinguish:

- Planned design.
- Confirmed architecture.
- Assumptions.
- Out-of-scope portions.

Never use a planned architecture diagram as evidence that the running environment behaves the same way.

## 5. Example: Submission Intake and Reading Portal

### 5.1. Scope

The example covers submission intake, reading, and backup/recovery flows. Automated grading and billing are outside the described design.

Assumed business policies:

- Learners read their own submissions.
- Graders read submissions within assigned scope.
- User identity is verified via an identity service.
- Permissions per submission come from application assignment data.
- Recovery administration has a distinct role and must be audited.

### 5.2. Element Dictionary

| ID | Element | Type and Responsibility |
| --- | --- | --- |
| E1 | User: learner or grader | External entity; submits work and requests reads per role |
| E2 | Identity service | External entity; provides authentication results or verification data |
| E3 | Central audit service | External entity; receives and stores events via defined interface |
| E4 | Recovery operator | External entity; requests recovery within authority |
| P1 | Submission and reading API | Authenticates, authorizes, and coordinates business logic |
| P2 | File access service | Reads and writes content on controlled internal requests |
| P3 | Backup and recovery function | Creates backups, restores, and verifies before opening service |
| D1 | Metadata and assignment store | Stores owners, submission–file links, assignments, and versions |
| D2 | Submission content store | Stores content and files |
| D3 | Backup store | Stores data copies and recovery metadata |

E3 is an external out-of-scope service, so it appears as an external entity. Internals of the audit service can be decomposed in a separate DFD if deep analysis is needed.

### 5.3. Context-Level Inputs and Outputs

| External Entity | Data Entering Modeled System | Data Exiting |
| --- | --- | --- |
| E1 | Token or session info, request, submission content | Submission result, authorized readable content, denial notice |
| E2 | Verification data or authentication result | Verification requests matching integration mechanism |
| E3 | Ingestion acknowledgment if supported by interface | Permitted audit events |
| E4 | Recovery request, approval reference, and scope | Status, result, and recovery evidence |

This is the context table for the example scope. Business and support flows are drawn separately below for readability, sharing one element dictionary.

## 6. Business Flow DFD

```mermaid
flowchart LR
    E1["E1 User"]
    subgraph APP["Application domain"]
        P1["P1 Submission and reading API"]
        D1[("D1 Metadata and assignments")]
        P2["P2 File access service"]
    end
    E2["E2 Identity service"]
    subgraph STORE["Content storage domain"]
        D2[("D2 Submission content")]
    end
    E3["E3 Central audit service"]

    E1 -->|"F01 Session, request, submission"| P1
    P1 -->|"F02 Result or authorized content"| E1
    P1 -->|"F03 Verification data per integration mechanism"| E2
    E2 -->|"F04 Result or verification data"| P1
    P1 -->|"F05 Query or update metadata"| D1
    D1 -->|"F06 Owner, assignments, file links"| P1
    P1 -->|"F07 File operation and defined scope"| P2
    P2 -->|"F08 Status or file content"| P1
    P2 -->|"F09 Write content or read query"| D2
    D2 -->|"F10 Content or storage result"| P2
    P1 -->|"F11 Business and permission audit"| E3
    P2 -->|"F12 File operation audit"| E3
    E3 -->|"F13 Business audit ack"| P1
    E3 -->|"F14 File audit ack"| P2
```

### 6.1. Reading the Diagram by Data

**F01 is not merely an HTTP request.** It can contain session data, submission ID, and user-controlled content. Each carries different needs: tokens are secrets in many schemes, submission IDs are references requiring authorization checks, and files are untrusted content.

**F04 does not decide submission permissions.** The identity service verifies the principal. Reading a submission still depends on D1 and business policies.

**F07 is a privileged interface for file operations.** P2 must distinguish valid internal requests from user-crafted data. Never assume a request from an internal network is automatically trusted.

**F11 and F12 are distinct data paths.** Audit should not receive all of F01 or F08 because that might copy tokens and submission contents into observability systems.

### 6.2. Arrows Represent Design, Not Proof of Controls

F07 includes "defined scope" to describe the intended contract. You still must verify P1 actually checks permissions, P2 actually limits operations, and no direct download path bypasses them.

The diagram also does not fully show ordering between writing D1 and D2. If consistency across both stores affects security or business logic, document states, versions, and partial-failure handling.

## 7. Backup and Recovery DFD

```mermaid
flowchart LR
    E4["E4 Recovery operator"]
    E2["E2 Identity service"]
    subgraph RECOVERY["Recovery execution domain"]
        P3["P3 Backup and recovery"]
    end
    subgraph LIVE["Live business data"]
        D1[("D1 Metadata and assignments")]
        D2[("D2 Submission content")]
    end
    subgraph BACKUP["Backup protection domain"]
        D3[("D3 Backup store")]
    end
    E3["E3 Central audit service"]

    E4 -->|"F15 Identity, request, and recovery scope"| P3
    P3 -->|"F16 Recovery status and result"| E4
    P3 -->|"F17 Backup query or recovery write data"| D1
    D1 -->|"F18 Metadata, assignments, and write result"| P3
    P3 -->|"F19 Content query or recovery write data"| D2
    D2 -->|"F20 Content and write result"| P3
    P3 -->|"F21 Backup content and version metadata"| D3
    D3 -->|"F22 Backup, version, and check info"| P3
    P3 -->|"F23 Identity verification request"| E2
    E2 -->|"F24 Verification result"| P3
    P3 -->|"F25 Backup and recovery audit"| E3
    E3 -->|"F26 Audit ingestion ack"| P3
```

### 7.1. Bidirectional Flows Must Be Explained

F17 and F18 depict both reading data to create backups and writing data during recovery. When the two operations differ in privileges, identity, or controls, split them into separate flows at a more detailed level.

Similarly, D3 to P3 is not just a "backup connection." It brings old data back into the live serving domain. Ask here:

- Which backup is selected and who decides?
- Are content and metadata at a consistent version?
- Was data altered prior to restoration?
- How are permissions, sessions, or assignments changed after the backup point handled?
- Must broader admin permissions be opened to restore?

### 7.2. Dependencies Not Yet Drawn in Detail

The diagram does not decompose key management, time sources, or preservation of permission changes newer than the backup. Record these in a dependency list or design questions.

If data is encrypted, specify where P3 obtains key-usage rights and how to access them if the primary system fails. If current permissions cannot be verified post-recovery, never treat stale permissions in the backup as valid.

One option uses a separately protected source of permission changes; another invalidates unverified permissions and requires re-confirmation before opening service. Update the DFD per the chosen option.

Surfacing gaps is a useful threat modeling outcome. It is not yet proof of an exploitable vulnerability, but an essential input for specifying recovery requirements.

## 8. Building a Data Flow Description Table

Arrows need supporting details for analysis. In this example, assume P1 and P3 query E2 on the status of credentials managed by E2. A design using local cryptographic key verification would have different F03, F04, F23, and F24 contents requiring updated descriptions.

| Flow | Source → Target | Primary Data | Items to Clarify |
| --- | --- | --- | --- |
| F01 | E1 → P1 | Session info, submission ID, action, submission content | Which fields user controls; size limits; identity source |
| F02 | P1 → E1 | Result or permitted submission | Authorization prior to return; error content; caching and download |
| F03 | P1 → E2 | Data to verify and P1 identity | Correct recipient; secret protection; service call permissions |
| F04 | E2 → P1 | Status, identifier, and auth conditions | Response authenticity, lifetime, and intended purpose |
| F05 | P1 → D1 | Query or update submission, owner, and file links | Database identity, query scope, source of update values |
| F06 | D1 → P1 | Assignments, business permissions, and file IDs | Versions, integrity, and handling of missing data |
| F07 | P1 → P2 | Operation, file ID, write content, and request scope | How P2 authenticates P1; preventing scope alteration or bypassing P1 |
| F08 | P2 → P1 | Content or operation result | Exact match to request; no excess data returned |
| F09 | P2 → D2 | Write data or content query | Read, write, delete permissions of P2; mapping submission to object |
| F10 | D2 → P2 | Content and storage result | Version, size, and integrity checks |
| F11, F12 | P1, P2 → E3 | Business and file operation events | Field selection, transit protection, latency bounds |
| F13, F14 | E3 → P1, P2 | Ingestion ack per audit contract | Where received, durability, and retry behavior |
| F15 | E4 → P3 | Identity, request, target backup, and approval ref | Recovery authority; preventing scope tampering |
| F16 | P3 → E4 | Progress, result, and evidence reference | Never return keys, tokens, or out-of-scope content |
| F17, F18 | P3 ↔ D1 | Queries, backups, recovery data, and status | Version consistency; handling stale permissions |
| F19, F20 | P3 ↔ D2 | Queries, recovery content, and status | Target data, write permissions, and integrity |
| F21 | P3 → D3 | Content backups, metadata, versions | Backup protection; retention policy; prevent P3 from destroying all sources |
| F22 | D3 → P3 | Selected backup and verification info | Provenance, exact version, required keys, and data state |
| F23, F24 | P3 ↔ E2 | Operator verification data and results | Do not confuse authentication with recovery authorization |
| F25, F26 | P3 ↔ E3 | Audit and ingestion ack | Record who recovered what, outcome, handling when audit is unavailable |

In this table, bidirectional notation is shorthand for two distinct numbered flows on the diagram. When one direction follows a different policy, describe each separately instead of assuming symmetry.

Real tables can add data classification, protocol, owner, retention, and confirmation status. Never include real token values, passwords, or keys for analysis.

## 9. Identifying Trust Boundaries

| ID | Boundary | Changing Assumption | Design Question |
| --- | --- | --- | --- |
| B1 | E1 and P1 | Inputs come from user-controlled devices, sessions, and data | How is identity verified; where are permissions and data checked? |
| B2 | P1, P3, and E2 | Application relies on an identity authority | Correct source, recipient, purpose, and current status? |
| B3 | P1 and P2 | One component requests file ops via service identity | Does P2 distinguish valid requests from forged or out-of-scope ones? |
| B4 | P2 and D2 | Logical permissions translate to storage object access | Are there direct storage paths or links bypassing checks? |
| B5 | E4 and P3 | Operator requests high-impact authority | Who may restore, with what approvals and scope? |
| B6 | P3 and D3 | Data enters or exits protected backup domain | Who can read, modify, delete, and invalidate recovery sources? |
| B7 | P1, P2, P3, and E3 | Operational data moves to audit storage | Could secrets leak, events be lost, or records be tampered? |
| B8 | Submission owners or class groups | A shared service handles resources for multiple principals | Are permission checks bound to each submission and assignment? |

B3 or B8 can exist even when components run inside the same cluster. B4 may sit behind a private network yet still require permission policies. Diagram frames merely suggest domains; this table explains the logical boundaries needing examination.

Never draw a boundary around a "trusted system" and ignore every internal flow inside it. A compromised service can use internal permissions to impact data stores or other components.

## 10. From DFD to Threat Scenarios

A description template:

> At [flow or component], [threat source] can perform [action] when [condition], impacting [asset] and leading to [consequence].

| ID | Flows or Boundaries | Scenario to Assess |
| --- | --- | --- |
| T01 | F01, F03, F04; B1, B2 | Forged, expired, or wrong-purpose session accepted, leading to identity spoofing |
| T02 | F01, F05 to F10; B3, B8 | User with valid session swaps submission or file ID to receive out-of-scope content |
| T03 | F01, F07, F09 | Oversized file or request exhausts intake and storage resources, disrupting submission availability |
| T04 | F07 to F10; B3, B4 | Unauthorized component calls P2 or accesses D2 directly, bypassing business authorization |
| T05 | F11, F12, F25; B7 | Tokens or submission contents copied into logs, or critical events fail to reach investigation store |
| T06 | F17 to F24; B5, B6 | Stale backup revives revoked permissions or restores mismatched versions |
| T07 | F15, F21, F22; B5, B6 | Overly privileged identity destroys both live data and recovery sources |
| T08 | F02, F08, F10 | Returned content mixes across requests or users due to bad mapping or caching |

These are **scenarios to analyze**, not a list of confirmed vulnerabilities. Inspect design, configuration, or behavior to see whether enabling weak conditions actually exist.

### 10.1. Follow Both Write and Read Directions

When writing submissions, ask who assigns ownership, who determines file IDs, and how partial writes are handled.

When reading, ask whether permissions are still valid, submission–file links are accurate, and any direct path bypasses checks.

Looking only at F01 while ignoring F02 misses returning the wrong data. Looking only at D2 while ignoring D1 misses the integrity of permission and object links.

### 10.2. Examine Support Paths Too

Audit flows can become data-disclosure paths. Backup flows can reintroduce stale data. Operators can be sources of mistakes or compromised identities.

A security DFD must cover these paths within appropriate scope, even though they rarely appear in daily user stories.

## 11. Translating Data Flows into Security Requirements

### 11.1. Requirement Template

A requirement can be written as:

> For [flow, data, and environment], [component] must [behavior or limit] when [condition], achieving [outcome]. Verify by [method] and store [evidence].

F codes pinpoint exact flows. P codes identify enforcement points. T codes explain why the requirement exists. Never merely write "secure inter-service connections" while ignoring content and permissions traversing those connections.

### 11.2. SEC-DFD-01 — Authenticate Correct Principal and Status

P1 and P3 must verify identity on non-public requests, confirming credentials are valid and match the intended usage purpose. Data from E2 is accepted only via designated authoritative sources and channels.

In the example, once a session is revoked at the authoritative source, intake points must stop accepting it within at most 5 minutes. Self-asserted client roles must not be treated as proof of permission.

- Related: F01, F03, F04, F15, F23, F24; T01.
- Verification: invalid, expired, revoked, or wrong-purpose sessions are rejected; valid sessions work properly.
- Evidence: identity-source configuration, revocation timestamps, and intake-point results.
- Owners: identity and application teams.

The revocation limit is measured from when revocation is recorded, not from when an account compromise began. Detection time requires separate evaluation.

### 11.3. SEC-DFD-02 — Submission- and File-Link-Level Authorization

P1 must check authorization for the action and target submission against D1 before requesting P2 to serve or modify content. The file ID used must validly link to the checked submission, never taken directly from caller-supplied fields to bypass that relationship.

P2 must restrict operations by service identity and valid F07 scope. Authenticated accounts outside ownership or assignment must not receive content.

- Related: F01, F05 through F10; T02, T04, T08.
- Verification: swap submission ID, swap file ID, use unassigned grader, and call P2 from unauthorized identity.
- Passing result: no out-of-scope data read or modified; authorized flows succeed.
- Evidence: authorization policy, submission–file mappings, and test outcomes.
- Owners: API, file service, and data teams.

If permissions or links can change concurrently with operations, specify how permission decisions bind to the actual object and version used.

### 11.4. SEC-DFD-03 — Restrict Identities and Access Paths

P1 may call only required file interfaces; P2 holds only storage permissions matching designed read/write functions. Business-flow identities must not have permissions to destroy all recovery sources in D3.

Users must not access D2 via a public path or alternative download route bypassing authorization policy. Backup-creation and recovery identities must have defined scopes rather than sharing one broad privilege across all P3 operations.

- Related: F07 through F10, F17 through F22; T04, T07.
- Verification: attempt direct access, use wrong service identity, and attempt out-of-scope ops in test environments.
- Passing result: all out-of-scope paths and identities are denied.
- Evidence: identity–permission matrix, active policies, and test results.
- Owners: platform, storage, and recovery teams.

Naming a single node P3 does not mean every internal function must share one identity. When needed, decompose P3 to show this separation.

### 11.5. SEC-DFD-04 — Input Data Limits

In the example, total file content of one submission request must not exceed 20 MiB. P1 or the designated intake component must enforce the limit on actual received bytes, rather than trusting client-declared size values.

Over-limit requests must terminate without creating a valid submission or readable out-of-policy files. Partially written data chunks must be cleaned up by temporary-data cleanup procedures.

- Related: F01, F07, F09; T03.
- Verification: payloads just below, at, and just above the limit; requests omitting size headers; mid-stream disconnects.
- Passing result: only compliant cases complete ingestion; partial data never becomes a valid submission.
- Evidence: test outcomes, D1 and D2 states, and relevant resource metrics.
- Owners: ingestion and storage teams.

A single-request limit does not control total concurrent load or total quota per account. Those limits must be further specified per usage and threat models.

### 11.6. SEC-DFD-05 — Protecting Data in Transit and at Rest

Flows carrying session data, submission content, and backups must be protected in transit per confirmed policy and authenticate the correct peer. D1, D2, and D3 must apply data-at-rest protection matching classification.

Do not place tokens or secrets in URLs, object names, or metadata fields not designed to hold secrets. In-scope backups and temporary data must also be governed.

- Related: F01 through F10, F17 through F24; T01, T04, T07.
- Verification: check each connection and store, test invalid peers and non-compliant access paths.
- Passing result: non-compliant peers or transport paths are rejected; actual configurations match policy.
- Evidence: list of connections, data stores, policies, and results.
- Owners: application, platform, and key-management teams.

Encryption does not replace SEC-DFD-02. A component holding decryption rights can still return data to the wrong person if business logic lacks checks.

### 11.7. SEC-DFD-06 — Sufficient Auditing Without Copying Secrets

F11, F12, and F25 must produce events containing reference identity, action, asset ID, timestamp, outcome, and correlation ID. Do not log full tokens, passwords, or submission contents.

In the example, events must arrive at E3 within at most 5 minutes. Contracts for F13, F14, and F26 must clearly define acknowledgment semantics, retries, and detection of missing or duplicate events.

- Related: T05.
- Verification: generate successful, denied, and mid-flight failed operations; measure latency; use canary synthetic data to hunt unauthorized copies in logs.
- Test E3 unavailability to confirm buffering, alerting, and event-handling behavior per chosen requirements.
- Evidence: sanitized sample events, timestamps, and reconciliation tables.
- Owners: application, audit, and operations teams.

Decide which operations may proceed when audit is unavailable, and within what bounds. A success response at a log-sending interface does not prove durable event persistence.

### 11.8. SEC-DFD-07 — Restoring Accurate Content and Permissions

Under the example's primary-store loss scenario, P3 must restore service with an RPO of at most 15 minutes and an RTO of at most 60 minutes per agreed measurement points.

RPO is the target for maximum data loss prior to an incident. RTO is the recovery time target; here measured from incident declaration until submission and read functions operate with verified data and permissions.

Permissions or sessions unverifiable post-recovery must not auto-activate merely because they exist in the backup. Content and metadata backups must have verified version consistency, and required keys must be accessible under approved authority.

- Related: F15 through F26; T06, T07.
- Verification: create timestamped synthetic data, alter permissions after backup creation, restore from old backup, and verify.
- Passing result: content, file links, and permissions are accurate; unauthorized principals are denied; time and data targets are met in the scenario.
- Evidence: drill logs, timestamps, version checks, keys, and post-recovery permission matrices.
- Owners: recovery, data, identity, and business owners.

Never broaden permissions just to hit time targets. If no mechanism yet exists to preserve or confirm current permissions, that design gap must be resolved before concluding compliance.

## 12. Traceability Matrix from DFD to Testing

| Threat | Primary Flows | Requirements | Required Evidence |
| --- | --- | --- | --- |
| T01 Spoofing or invalid session use | F01, F03, F04, F15, F23, F24 | SEC-DFD-01, SEC-DFD-05 | Credential matrix and source checks |
| T02 Unauthorized reading | F01, F05 to F10 | SEC-DFD-02 | Tests across callers, submissions, and file IDs |
| T03 Ingestion resource exhaustion | F01, F07, F09 | SEC-DFD-04 | Size boundary tests and partial-write handling |
| T04 Calls bypassing API | F07 to F10 | SEC-DFD-02, SEC-DFD-03 | Service identity tests and direct storage paths |
| T05 Data leakage or lost audit | F11 to F14, F25, F26 | SEC-DFD-06 | Log field checks, latency, and event reconciliation |
| T06 Restoring stale permissions or mismatched versions | F17 to F24 | SEC-DFD-07 | Drill with permission changes after backup point |
| T07 Destroying recovery sources | F15, F21, F22 | SEC-DFD-03, SEC-DFD-05, SEC-DFD-07 | Destructive permission tests and key dependency checks |
| T08 Mixed data returned | F02, F08, F10 | SEC-DFD-02 | Concurrent multi-user tests and content comparison |

This table is an evidence plan, not a report claiming tests have run. Upon execution, record version, environment, conditions, synthetic data, and actual results.

A denied case must inspect both primary payloads and auxiliary information. Never check only response status codes while ignoring filenames, previews, or accompanying fields.

## 13. Maintaining DFDs When Architecture Changes

### 13.1. Adding Direct Link Downloads

Suppose the system lets users download from a storage service via pre-issued links. Flow E1 no longer goes solely through P1 and P2.

Represent the storage service's file-serving interface as a process or service entity fitting the scope, then connect it to D2. Do not use a logical data-store icon to obscure that interface's authentication responsibilities.

New questions:

- Who issues the link and based on permissions at what time?
- Can anyone holding the link download without another identity?
- What lifetime, scope, and revocation mechanism does the link have?
- Where could the link appear in logs, history, or shared spaces?
- After permission revocation, does the download path still work?
- Where are audit events generated?

You cannot keep the old DFD unchanged and claim SEC-DFD-01 and SEC-DFD-02 still hold for the new path.

### 13.2. Adding Asynchronous Processing

If adding a queue and worker for previews or grading, add:

- Job payloads sent to the queue.
- Identities of sender and processor.
- Data to read and outputs to write.
- How jobs bind to submissions and permission scopes.
- How duplicate jobs, expirations, or permission changes while queued are handled.
- Network permissions and secrets reachable by the worker.

Learner-submitted content does not become trusted merely by passing through a queue. If a worker parses or executes that content, evaluate additional isolation boundaries and resource limits.

### 13.3. Other Changes Requiring Updates

- Adding user groups or shared customer tenants.
- Moving data to different regions, services, or administering parties.
- Changing identity mechanisms, permission caches, or assignment sources.
- Adding exports, support tools, or error-collection destinations.
- Changing backups, keys, or recovery procedures.
- Discovering an existing real access path absent from the diagram.

A DFD should include scope, version, owner, and a list of open questions. Upon major changes, update related flows, threats, requirements, and verification tests together.

## 14. Common Mistakes

| Mistake | Problem | Fix |
| --- | --- | --- |
| Arrows labeled only with protocol names | Unclear what data and permissions traverse them | Specify main content, source, and target |
| Unexplained bidirectional arrows | Inputs and outputs may differ in sensitivity and controls | Split directions or describe each flow explicitly |
| Equating boundaries with subnets | Misses identity and privilege differences on the same network | Record trust assumptions and administrative domains |
| Drawing only happy-path user flows | Misses audit, errors, admin, and recovery | Include supporting data paths |
| Treating valid tokens as read access to all data | Confuses authentication with authorization | Bind identity to resources and actions |
| Assuming arrow labels prove controls | Diagrams only express intent | Inspect design, configuration, and behavior |
| Dropping direct download paths to keep diagrams simple | Hides control-bypass routes | Depict the interface actually serving content |
| Over-detailing too early | Hard to see boundaries and maintain consistency | Start from context, decompose per analytical need |
| Attaching threats to DFD and treating them as confirmed defects | Conclusions exceed evidence | Separate scenarios, assumptions, and actual findings |
| Using an old DFD for a new version | Requirements and tests miss new flows | Manage versions and update traceability |

## 15. Self-Practice Exercise

A service lets employees upload, search, preview, and share documents within teams. The service uses an identity provider, object storage, a preview-generation worker, and an audit store. Data is backed up daily.

Perform the following:

1. Define scope, assets, and external entities.
2. Draw a context level with data-named inputs and outputs.
3. Decompose API, authorization check, file service, and worker.
4. Assign IDs to components, stores, and each flow direction.
5. Note boundaries where identity, permissions, or administering party change.
6. Add search, previews, audit, and recovery.
7. Pick three threat scenarios tied to flow IDs.
8. Write one authentication, one authorization, one audit, and one recovery requirement.
9. State tests and evidence for each requirement.
10. Update the DFD when adding time-limited direct download links.

Self-check:

- Does every arrow specify exact data rather than just "API call"?
- Are there unexplained read or write paths on any data store?
- Is any permission source merely assumed rather than verified?
- Whose permissions does the worker use and which secrets can it reach?
- Can unauthorized users see titles or previews?
- Could audit flows contain secrets or document contents?
- Can recovery reopen revoked permissions?
- Does the child level account for all parent-level inputs and outputs?
- Which threats are assumptions and which already have weakness evidence?
- Does the diagram represent the version currently under evaluation?

## 16. Key Takeaways

DFDs help view a system through its data: sources, processing, storage, outputs, and trust boundaries. A diagram's value lies in the questions it clarifies, not the count of shapes and arrows.

A security-requirements DFD must connect to flow tables, threat scenarios, measurable requirements, and verification evidence. Upload, export, audit, administrative, and recovery paths must be examined alongside business flows; when architecture changes, those links must be updated too.
