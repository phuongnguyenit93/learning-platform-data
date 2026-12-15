# Integrated Practice: Building a Threat Model with STRIDE

## 1. Objectives and Deliverables

A **threat model** describes harmful outcomes that could happen to a system, the conditions enabling them, and appropriate mitigations. **STRIDE** is a structured prompting approach to identify threat categories; it does not calculate risk levels on its own and does not by itself prove an implementation has vulnerabilities.

In the security requirements module, the goal of this exercise is to translate the threat model into specific, measurable, and verifiable commitments. A list of attack names or a table checking off all six STRIDE letters is not yet a complete deliverable.

The submission must include:

1. Scope, assets, protection goals, and unconfirmed assumptions.
2. System model with principals, processes, data stores, flows, and trust boundaries.
3. List of threat scenarios with actors, preconditions, paths, and consequences.
4. Justified prioritization, separating risk level from certainty level.
5. Remediation requirements, enforcement points, and acceptance criteria.
6. Links to tests, drills, evidence, and accountable owners.
7. Residual risks along with re-review conditions.

Learners should build an initial draft before comparing with the sample. Identifiers, thresholds, and business decisions in this exercise are assumptions for practice, not default policies for every system.

## 2. Understanding the Six STRIDE Categories Properly

### 2.1. From Threat Categories to Concrete Questions

| Category | Meaning | Prompting question | Example in the learning platform |
| --- | --- | --- | --- |
| S — Spoofing | Impersonating or using an identity to be treated as another principal | How does the system know who the sender truly is? | Someone holding a stolen session token acts under support identity |
| T — Tampering | Unauthorized modification of data or state | Can a principal alter messages, metadata, configuration, or content? | Changing the organization scope in a job message |
| R — Repudiation | Denying an action under conditions lacking proper accountability basis | Can the system prove which action was recorded, by which identity? | Downloading a report while audit logs only a shared service account |
| I — Information disclosure | Exposing information to an unauthorized principal | Through which paths can data leave the protection boundary? | A user in A downloads a report belonging to B |
| D — Denial of service | Eliminating or degrading service availability for legitimate principals | Can resources be exhausted or critical dependencies disrupted? | One organization fills up the export job queue |
| E — Elevation of privilege | Gaining permissions or performing actions beyond granted privileges | Can a low-privilege principal cause a high-privilege component to act on its behalf? | A user causes the worker to read data outside permitted scope |

STRIDE maps to different protection properties, such as authentication, integrity, accountability, confidentiality, availability, and authorization. A single event may affect multiple properties.

### 2.2. Do Not Force Every Scenario into a Single Letter

Changing the organization field in a job may involve tampering, leading to elevation of privilege and information disclosure. Record the primary category plus related categories if helpful, then keep one unified scenario record instead of duplicating it into three separate risks to inflate counts.

An authenticated user reading someone else's data is usually a resource-authorization issue. Do not label every unauthorized action as spoofing merely because the actor is an attacker.

Repudiation is not completely addressed simply by saying "we have logs". Examine recorded identities, integrity, origin, and attribution limits. An event using valid credentials does not by itself prove which specific human controlled those credentials.

### 2.3. Threat, Vulnerability, and Risk Are Different Conclusions

- A threat describes a harmful possibility or scenario.
- A vulnerability is an exploitable weakness; claiming it is confirmed requires corresponding evidence.
- Risk considers likelihood and impact of the scenario in context.
- A control is a measure used to address part or all of a harm path.
- A requirement defines mandatory behavior or properties that must be proven.

A hypothesis like "the worker might trust the organization field from the message" is not yet a confirmed vulnerability. However, it suffices to raise design questions and specify requirements preventing out-of-scope processing.

## 3. Problem Statement: Multi-Organization Report Export Feature

### 3.1. Business Context

A learning platform serves multiple organizations. Users with export permissions request learner reports; the API creates a job, a queue delivers the message, and a worker reads data and writes a file. The requester checks status and downloads via a content-delivery gateway.

Support staff may read or act only within an approved temporary-permission scope. They do not inherently have permissions across all organizations. Administrators of organization A also have no permissions in B merely because their role name is the same.

Reports contain learner IDs, names, contact details, and learning progress, assumed to be sensitive data. Beyond report content, protect permission state, job metadata, access credentials, audit events, and recovery backups.

### 3.2. Finalized Decisions for the Exercise

| Item | Rule used in the exercise |
| --- | --- |
| Organization relation | Each job and report belongs to exactly one organization; principal permissions must be evaluated within that organization |
| Report viewer | Only the original requester, while still holding sufficient export permissions for the report scope, may view status and download |
| Sensitive authentication | Creating sensitive reports requires appropriate MFA, completed no more than 5 minutes before the operation |
| Active revocation | All new download requests must reflect permission changes within at most 60 seconds from when the authoritative source records success |
| Support grants | Dedicated scope, action, and approval; maximum 30 minutes, valid when `startsAt <= now < expiresAt` |
| Download path | The sample permits downloads only via the content-delivery gateway, issuing no external direct-read URLs |
| Quotas | Must be controlled per organization; specific values must be decided from load needs and data before locking requirements |
| Audit | Sensitive decisions must have events per specified semantics and durability |
| Recovery | Must not reactivate revoked permissions or expired grants |

Do not add the 60-second revocation propagation limit onto the natural duration of a grant. Exact-boundary expiration and active revocation are two distinct conditions.

### 3.3. Scope and What Is Not Assumed on Your Behalf

Scope covers creation, processing, status viewing, downloading, audit, temporary data, permission changes, and related recovery. Processes use dedicated technical identities, but technical permissions do not replace the initiator's business conditions.

The external identity service provides authentication results; business permission sources reside in application data. The sample assumes the API and download gateway call the identity service to verify credentials. If a real design verifies locally, describe how trusted keys, configurations, and lifecycles are obtained.

Storage encryption is platform-provided in the example. If adding application-layer encryption or a separate key service, supplement flows, permissions, and recovery dependencies; do not treat the word "encryption" as sufficient description.

## 4. System Modeling and Trust Boundaries

### 4.1. Main Data Flow View

```mermaid
flowchart LR
    E1["E1 - User browser"]
    E2["E2 - Identity service"]
    subgraph APP["Application processes"]
        P1(("P1 - Job API"))
        P2(("P2 - Worker"))
        P3(("P3 - Download gateway"))
    end
    subgraph DATA["Data services"]
        D1[("D1 - Business and permissions")]
        D2[("D2 - Queue")]
        D3[("D3 - Report store")]
    end
    E1 -->|F01 job request| P1
    P1 -->|F02 result or status| E1
    P1 <-->|F03 verification and result| E2
    P1 <-->|F04 query, update, and result| D1
    P1 -->|F05 job message| D2
    D2 -->|F06 deliver message| P2
    P2 <-->|F07 data, permissions, and status| D1
    P2 <-->|F08 write file and storage result| D3
    E1 -->|F09 download request| P3
    P3 -->|F10 content or error| E1
    P3 <-->|F11 verification and result| E2
    P3 <-->|F12 permissions and report metadata| D1
    P3 <-->|F13 read request and content| D3
```

Bidirectional edges on F03, F04, F07, F08, F11, F12, and F13 group requests with responses for diagram readability. In the dictionary, specify each direction's data explicitly. The diagram does not by itself prove the order of checking permissions before reading or returning content; requirements and tests must verify that.

The DATA grouping is for layout and does not assert that stores share permissions or administrative domains. Do not treat all internal application components as equally trustworthy.

### 4.2. Abbreviated Flow Dictionary

| Flow | Data to know |
| --- | --- |
| F01, F09 | Identity credentials, action, caller-proposed job or resource ID, and parameters |
| F02, F10 | Permitted results, status, or content; errors must not carry out-of-scope data |
| F03, F11 | Verification request via service's technical identity and policy-compliant authentication result; not yet report permissions |
| F04 | Queries for permissions and org relations, job writes; responses include permitted scope, metadata, and write results |
| F05, F06 | Job ID, initiator, organization, data scope, and delivery or retry metadata |
| F07 | Execution-condition queries, learner data, and status updates; responses include data and scoped results |
| F08 | File and metadata sent to store; responses include reference, version, or error, without self-creating user download rights |
| F12 | Queries for requester relation, ownership, status, and permissions; response serves as decision input at download gateway |
| F13 | Read request for exact object and version plus returned content; data may be plaintext at app layer despite encryption at rest |

Do not put user passwords or tokens into queue messages just to make worker processing convenient. If a dedicated delegation credential is needed, describe its mechanism, scope, and lifecycle.

### 4.3. Mandatory Views Outside the Main Diagram

| Supplementary component or flow | Content to declare | Threat question |
| --- | --- | --- |
| P4, D4 — audit ingestion and storage | Events from P1–P3, write ack or failure, read and admin permissions | Can events be altered, lost, or forged? |
| P2 temporary files | Location, permissions, data, lifetime, and cleanup on error | Are plaintext copies outside the protected results store? |
| Permission or metadata caches | Decision-affecting attributes, source, and maximum staleness | Can permissions be misused across principals or organizations? |
| Backups and recovery processes | Data, configs, keys, identities, operators | Can old permissions be restored or data become unreadable? |
| Administration and grant issuance | Approving principal, target, action, and audit | Can someone self-approve, alter scope, or use past expiration? |

The sample declares these views to maintain analysis scope. When preparing a full submission, provide matching diagrams or detailed dictionaries for the chosen design. Do not use splitting diagrams as an excuse to drop them from the threat list.

### 4.4. Boundaries to Evaluate

- TB-01: browser to application processes; caller-supplied data is not authoritative truth.
- TB-02: application to identity service; must verify the right partner and meaning of credentials.
- TB-03: processes to D1 and D3; technical identities and read/write permissions may be broader than the caller's.
- TB-04: API to queue to worker; changes timing, state, and executing principal.
- TB-05: audit domain; event-emission permissions differ from reading, editing, or terminating retention of evidence.
- TB-06: backup and recovery domain; historical state is not automatically current permission state.
- TB-L: logical boundary between organizations, even when data shares tables or servers.

Every boundary needs authoritative sources for identity, permissions, resource relationships, and time. Being on an internal network does not replace those conditions.

## 5. Using STRIDE for Structured Scenario Discovery

### 5.1. Walking Components, Flows, and Boundaries

For each process, store, or flow, use the six categories as prompting questions. Not every cell must produce a new threat, and no scenario should be omitted merely because it does not fit a table's naming style.

| Target | Prompting questions |
| --- | --- |
| Entities and identities | Whom could a sender impersonate, whose credentials could be misused, or which action could be denied? |
| Processes | Can it be tricked into misusing privileges, processing wrong data, leaking output, or exhausting resources? |
| Data stores | Who can read, alter, delete, degrade availability, or undermine history? |
| Data flows | Can it be altered, eavesdropped on, replayed, routed to the wrong object, or overwhelm receivers? |
| Trust boundaries | Which attributes controlled by a lower-privilege party is the receiver trusting, and what happens when trusted sources fail? |
| Lifecycle | After retries, revocation, expiration, key rotation, or recovery, which assumptions might no longer hold? |

This is a questioning technique, not a matrix asserting each target type maps only to fixed STRIDE letters. One scenario can span multiple targets and multiple categories.

### 5.2. Threat Record Template

Each record needs:

1. Stable ID, behavior name, and relevant STRIDE categories.
2. Impacted assets, protection goals, components, or flows.
3. Actor and capabilities, including valid existing permissions if any.
4. Preconditions and assumptions to confirm.
5. Sequence of actions detailed enough to show the path to harm.
6. Existing controls, evidence, and their limits.
7. Consequences, blast radius, certainty level, and prioritization rationale.
8. Remediation direction, requirements, enforcement points, verification method, and owner.

A line like "risk of SQL injection" does not tell us the data, permissions, or consequences of the problem. Technical names may be included as extra context, but the record must still explain the harm path.

### 5.3. Separate Observations, Assumptions, and Items to Verify

If you have not yet checked whether P3 re-evaluates permissions, record it as an open question. If testing showed user A downloaded report B, record the evidence and corresponding version.

Do not turn "no bug seen yet" into "no abuse path exists". Nor call every hypothesis a confirmed vulnerability. Both mistakes distort priorities and decisions.

## 6. Sample Threat Catalog for Comparison

### TM-01 — Using a Stolen Session Under an Authorized User's Identity

**Category:** S, potentially leading to I or E. **Location:** E1, F01, F09, P1, and P3. **Precondition:** malicious actor holds session credentials still accepted by the server.

**Harm path:** actor uses the session to create or download reports under the victim's identity. If sensitive operations do not check MFA freshness, the abuse window may exceed desired policy.

**Consequence:** data served under victim's permissions, making it hard to distinguish who actually controlled the session. **To verify:** session credential protection, lifetimes, step-up, and revocation effectiveness across all content-delivery points.

MFA alone does not block all uses of a stolen session and does not replace permission checks. Requirements must specify which operations demand fresh proof.

### TM-02 — Unauthorized Source Enqueues a Job

**Category:** S and E. **Location:** F05, F06, D2, P2. **Precondition:** a path exists to write to the queue or forge a message that the worker treats as a valid job.

**Harm path:** actor places a well-formed message into D2; P2 uses service privileges to read data. Checking merely that `requesterId` is present does not prove the requester or publisher was authorized.

**Consequence:** unapproved job execution, out-of-scope data access or generation. **To verify:** publisher identity, queue permissions, binding messages to jobs in D1, and how the worker evaluates execution conditions.

### TM-03 — Altering Organization or Scope in a Message

**Category:** T, E, I. **Location:** F05–F07. **Precondition:** actor can modify a message or job attribute that the worker trusts.

**Harm path:** switching organization A to B or expanding scope; the worker fails to cross-check system-managed relationships and directly uses the altered field.

**Consequence:** report contains out-of-scope data. **To verify:** binding of requester, organization, scope, and permission state; integrity protection addresses only part of the issue if an authorized sender can still request out-of-scope data.

### TM-04 — Altering Content or Reference of an Approved Report

**Category:** T and I. **Location:** D1, D3, F08, F12, F13. **Precondition:** ability to alter files, versions, or object-selection metadata outside intended purpose.

**Harm path:** download gateway checks permissions on report A yet reads another object because metadata was altered, or content was overwritten after the check step.

**Consequence:** returning wrong data, cross-organization leaks, or broken integrity. **To verify:** job–object–version relations, write permissions, protections against TOCTOU changes between check and use, and publication conditions.

### TM-05 — Inability to Attribute Action to Initiating Principal

**Category:** R. **Location:** P1–P4, D4. **Precondition:** events record only the worker identity or a shared service account.

**Harm path:** user creates a job, worker reads, and download gateway serves data without linkage to initiator, organization, and resource. When questioned, there is insufficient basis to reconstruct the action chain.

**Consequence:** impaired investigation, revocation, and impact assessment. **To verify:** field semantics, correlation IDs, durability, and audit coverage; do not infer human identity solely from an account name.

### TM-06 — Modifying or Losing Decision History

**Category:** R and T. **Location:** P4, D4, audit admin permissions. **Precondition:** the same identity can perform sensitive operations and delete or rewrite trails without adequate independent reconciliation.

**Harm path:** after access, the principal alters or deletes events, preventing re-verification of timestamps and action scope.

**Consequence:** untrustworthy investigative conclusions. **To verify:** separation of duties, change history, integrity mechanisms, retention periods, and admin-action logging channels. A digest of collected records does not prove the source was unaltered before collection.

### TM-07 — Downloading Unauthorized Resources Using Real IDs

**Category:** I and E. **Location:** F02, F09–F13, TB-L. **Precondition:** a valid user knows another user's report or job ID.

**Harm path:** P1 or P3 checks only login status or role name without checking organization, initiator, and report permission scope.

**Consequence:** unauthorized status, metadata, or content exposure. **To verify:** real existing resources of another organization and another user in the same organization; unpredictable IDs do not replace permission checks.

### TM-08 — Data Leakage via Temp Copies, Errors, or Events

**Category:** I. **Location:** P2, temporary data, F02, F10, D4. **Precondition:** side channels retain or emit sensitive data outside policy.

**Harm path:** report contents appear in errors, tokens appear in logs, or temporary files remain readable after job failure.

**Consequence:** data leaves the protection boundary even though the main download path checks permissions. **To verify:** storage locations, lifecycles, read permissions, and data on error paths; do not collect extra real data merely for debugging convenience.

### TM-09 — Exhausting Export Resources of Other Organizations

**Category:** D. **Location:** P1, D2, P2, D1, and D3. **Precondition:** a valid account can submit many jobs or very heavy requests.

**Harm path:** filling queues, occupying workers, connections, or storage so other organizations cannot finish work. Per-node or per-IP limits may not match the unit needing protection.

**Consequence:** availability degradation and higher costs. **To verify:** per-organization quotas, queued and running counts, sizes, scheduling fairness, cancellation, and mid-step failures.

### TM-10 — Dependency Failure Crippling or Weakening Processing Paths

**Category:** D; may lead to I or E if fallback is wrong. **Location:** E2, permission source, P4, and dependent processes.

**Harm path:** losing the identity, permission, or audit service causes jobs to hang, retry infinitely, or cause the application to fail open using stale data past limits.

**Consequence:** availability loss or unauthorized access opening. **To verify:** timeouts, retry limits, feedback mechanisms, and failure modes. Mandatory checks must not be disabled just to keep reporting the service healthy.

### TM-11 — Self-Expanding Support Grants or Roles

**Category:** E and T. **Location:** Admin API, permission data, grants. **Precondition:** principal can influence security fields or non-independent approval workflows.

**Harm path:** self-approving, switching target cohort or organization, adding export permissions, or extending duration without a valid decision.

**Consequence:** local or temporary permissions become broad and long-lived. **To verify:** who may assign what to whom, time sources, expiration boundaries, and audit; a 30-minute limit means nothing if another path still accepts the grant.

### TM-12 — Old Permissions Returning After Retries or Recovery

**Category:** E, potentially leading to I or T. **Location:** D1, D2, backups, P2, and P3. **Precondition:** restoring or replaying state from before permissions were revoked.

**Harm path:** old jobs execute under historical permissions, or restored backups treat expired grants as active. Current permission sources are not reconciled before reopening.

**Consequence:** terminated permissions can serve data or allow state edits again. **To verify:** recovery rules, timing, trust anchors, handling unverifiable info, and identity/key dependencies.

## 7. Prioritizing Without Turning STRIDE into a Scoring Rubric

### 7.1. STRIDE Identifies Categories, Not Severity Levels

A threat in E is not automatically more severe than I, and spanning more letters does not inherently make risk higher. Consider assets, access paths, preconditions, blast radius, and evidenced controls.

| Dimension | Assessment questions |
| --- | --- |
| Accessibility | Which account, grant, service identity, or admin privilege is required? |
| Execution conditions | Does the path exist, is it repeatable or automatable, and does it depend on hard-to-meet steps? |
| Impact | Which data, how many organizations, disruption duration, and recoverability? |
| Control effectiveness | Is there current evidence, or only descriptions and plans? |
| Detection and containment | Can it be noticed and stopped before harm continues? |
| Certainty level | Is the conclusion based on observations, records, assumptions, or missing info? |
| Mandatory conditions | Are there confirmed non-waivable requirements or obligations? |

Having no historical incidents does not prove low likelihood if the system fails to log or retain sufficient trails. Storage encryption does not count as preventing unauthorized users when the application still decrypts and returns data.

### 7.2. Separate Risk Level from Certainty Level

TM-07 may carry high impact while it is not yet known whether P3 checks permissions fully. The proper conclusion is urgent verification given impact and accessibility—not labeling it "low" because no bug was seen, or "exploited" merely because potential impact is large.

If the organization uses rating scales and matrices, follow the agreed level descriptions and rules. Do not multiply ordinal ratings together and interpret the product as probability or quantitative loss. Record the rationale so decision-makers can inspect it.

### 7.3. Keep Three Risk States Separate

- Baseline/inherent risk must define which controls are excluded from the evaluation.
- Current residual risk relies on existing controls and actual evidence.
- Target risk is the expectation after an incomplete plan, accompanied by conditions to prove.

An approved design or assigned ticket does not reduce current risk by itself. Risk acceptance is an accountable decision within authority; it does not turn an unmet requirement into a met one.

## 8. Turning Threats into Security Requirements

### 8.1. Targeted Mapping and Enforcement Points

| Requirement | Commitment to specify | Primary threats | Where enforced |
| --- | --- | --- | --- |
| SR-ST-01 | Verify identity, session, and MFA freshness for sensitive operations | TM-01 | P1, P3, and relevant session stores |
| SR-ST-02 | Only principals permitted for the right org, initiator, and resource scope may view or download | TM-07 | P1, P3, D1 queries |
| SR-ST-03 | Authorized publishers; messages bound to valid jobs; worker evaluates business permissions per required timing | TM-02, TM-03, TM-12 | P1, D2, P2, D1 |
| SR-ST-04 | Object metadata and versions must correlate to the exact authorized report without unauthorized alteration | TM-04 | D1, D3, P2, P3 |
| SR-ST-05 | Sensitive data, temp copies, errors, and backups protected per policy; no secrets in logs | TM-08 | Flows, stores, P2, P4 |
| SR-ST-06 | Audit has sufficient semantics, provenance, durability, permissions, and lifecycle for scoped investigation | TM-05, TM-06 | P1–P4, D4 |
| SR-ST-07 | Per-organization quotas and resource allocation with clear retry and concurrency limits | TM-09, TM-10 | P1, D2, P2, and dependencies |
| SR-ST-08 | Grants issued only with proper authority, scope, action, and duration; no self-elevation or extension | TM-11 | Admin API, permission source, usage points |
| SR-ST-09 | Active revocation and expiration take effect within limits at every data-serving point | TM-01, TM-07, TM-11, TM-12 | Permission source, caches, P2, P3 |
| SR-ST-10 | Recovery of data, keys, configs, and permissions satisfies safe-reopening conditions | TM-10, TM-12 | Recovery process and current sources |

The rows above are a framework, not every detailed requirement. A row containing multiple independent commitments must split into records with dedicated criteria. Do not close SR-ST-06 merely because a sample event has all fields while audit deletion rights remain unassessed.

### 8.2. Example Read and Download Permission Requirement

> For status-view or report-download requests, P1 or P3 must determine the initiator, owning organization, and report scope from system-managed relationships. Allow only when the caller is the initiator and still holds sufficient permissions for that scope per current policy. If allow conditions cannot be established, reject without disclosing out-of-contract content or metadata.

Expected outcomes must cover side effects: rejected requests create no download paths, copy no content to public locations, and log no sensitive data in errors. Decision auditing remains permitted per corresponding requirements.

### 8.3. Example Audit and Error-Path Requirement

> Job creation, execution, publication, and content-delivery decisions must emit events linking initiator, executing identity if different, organization, resource, action, outcome, timestamp, and correlation ID. Do not write session tokens, keys, or report content into events.

If the exercise requires durable writes before publishing data, specify the exact acknowledgment point and failure behavior. A response from a non-durable buffer does not meet that commitment. Indexing events into a search store may have its own timing target.

Logging capability alone does not solve all of TM-05 and TM-06. Access controls, change history, integrity, time sources, and evidence usage rules are also needed.

### 8.4. Quota Requirements Missing Parameters Are Not Ready for Implementation

"Must limit export jobs" must be completed with limit units, queued count, running count, data size, calculation window if any, response behavior, and concurrency conditions.

Assign an owner to gather load data and decide parameters before approval gates. Do not invent numbers to fill tables, nor mark specs containing TBDs as complete.

## 9. Designing Verification for Each Harm Path

### 9.1. Positive, Negative, and Failure Cases

| Test case | Related threat, requirement | What must be proven |
| --- | --- | --- |
| TC-ST-01 | TM-01, SR-ST-01 | Valid credentials work; missing, invalid, or expired do not execute sensitive operations |
| TC-ST-02 | TM-02, SR-ST-03 | Identities lacking publish permission cannot inject valid jobs into processing |
| TC-ST-03 | TM-03, SR-ST-03 | Wrong-org or wrong-scope messages do not cause the worker to read out of scope |
| TC-ST-04 | TM-04, SR-ST-04 | Altering metadata, object, or version does not return content of an unauthorized resource |
| TC-ST-05 | TM-05, SR-ST-06 | API–worker–download gateway chain traces accurately to right initiator and organization |
| TC-ST-06 | TM-06, SR-ST-06 | Unauthorized edit, delete, or export of audit is prevented or detected per spec |
| TC-ST-07 | TM-07, SR-ST-02 | Real out-of-scope resources are denied; valid resources still work |
| TC-ST-08 | TM-08, SR-ST-05 | Error paths and temp copies do not leak data or secrets out of policy |
| TC-ST-09 | TM-09, SR-ST-07 | Quotas not exceeded under contention; cross-org impact stays within finalized criteria |
| TC-ST-10 | TM-10, SR-ST-07 | Dependency failures cause no infinite retries or bypass of mandatory checks |
| TC-ST-11 | TM-11, SR-ST-08 | No self-approval, scope alteration, or grant usage at and past expiration |
| TC-ST-12 | TM-12, SR-ST-09, SR-ST-10 | Stale jobs and recovery do not revive permissions outside current conditions |

Cases should use controlled test identities, resources, and data. Performing actions on real systems is unnecessary to complete this specification exercise; any actual verification must stay within authorized scope.

### 9.2. Checking Time Semantics Accurately

For grants with interval `startsAt <= now < expiresAt`, test right before, at, and right after each boundary at the chosen resolution. For MFA "no older than 5 minutes", exactly 5 minutes still meets freshness in this exercise, though lacking permissions must still deny.

For active revocation, let T0 be when the source records success. Starting at T0 plus 60 seconds, all new in-scope download requests must be rejected if permissions are gone. Before the deadline, early rejection is permitted; do not require allowing until the deadline.

One fast measurement does not prove the limit across all nodes and failure states. Combine design, configuration, cache, boundary, and execution-path reviews. Do not use averages to close a maximum commitment if the requirement is not written as an average.

### 9.3. Evidence Must Bind to Versions

Record build, configuration, environment, requirement version, test data, measurement timestamps, and concrete results. Mocking the permission source can test failure branches, but does not prove real platform permission policies.

Test case definitions differ from execution results. Having a test name in a matrix shows only planning, not requirement satisfaction. Unrun, blocked, failed, and partially passed items must be displayed separately.

## 10. Deep Dive on One Scenario: Downloading Reports After Revocation

### 10.1. Causal Chain Description

Suppose user U creates a report while authorized. Later, permissions are revoked, but P3 uses cached permissions for too long or a download path skips re-checking. U sends a new download request past the 60-second limit and still receives content.

This scenario can be recorded under I and E. If input is altered to switch to another resource, T also applies; do not add letters just to pad counts.

The asset is the sensitive report. Precondition is U holding still-accepted access credentials or identifiers. Consequence is continued data disclosure after permissions ended; successfully downloaded data can be retained outside the system.

### 10.2. Evaluating Controls Along the Actual Path

MFA at job creation does not automatically block downloads using an old session. Encryption in D3 does not stop P3 from returning plaintext if permission policy is bypassed. Audit supports investigation, but cannot reclaim already-served data.

The solution must address all content-delivery points, cache durations, decision sources, and dependency failures. If the design switches to direct URLs, add that path to the model and test corresponding revocation rather than keeping P3 test results only.

### 10.3. What Remains After Requirements Are Met

Even when revocation is verified within limits, U could have downloaded before the change took effect. A user still holding valid permissions could also abuse granted intent. Those scenarios require separate decisions on data limits, permissions, detection, or other controls.

Do not promise to revoke already-downloaded data via server-side permission changes alone. Behavior for open streams also needs its own commitment if interruption is required.

If the solution is incomplete, report current risk under existing effectiveness while retaining target levels and conditions to prove. That provides the basis for authorized release scoping or temporary mitigations.

## 11. Maintaining the Model Across the Requirements Lifecycle

### 11.1. Keep Identifiers and Statuses Separate

A threat model needs scope, version, owner, basis, assumptions, and review date. TM-01 or SR-ST-02 must link to exact content, not table row numbers that shift when sorted.

Track threat statuses separately: identified, under verification, decided, requirement implemented, and requirement verified. Do not close a threat merely by creating a ticket. When accepting residual risk, retain scope, authority, duration, and re-review conditions.

### 11.2. Bidirectional Traceability

```text
TM-07: unauthorized report access
  -> TB-01, TB-03, TB-L
  -> F02, F09, F10, F12, F13
  -> SR-ST-02 and relevant conditions of SR-ST-09
  -> Design of permission source, ownership relationships, and content-delivery point
  -> TC-ST-07, permission-change cases, and dependency-failure cases
  -> Versioned evidence and scoped conclusions
```

From evidence, you must find the requirements and scenarios it supports. From design changes, you must find which conclusions need re-review. Avoid maintaining two independent manual linkage tables prone to diverging.

### 11.3. Re-Review Triggers

Assess impact when adding organizations, data types, roles, APIs, download paths, integrated services, permission sources, or caches. Changing encryption, key management, audit, or recovery can also invalidate prior assumptions.

Incidents, test findings, or new drills must feed back into the model. You need not re-run every check after every change, but must identify affected parts and the basis for retaining or replacing prior evidence.

## 12. Submission Self-Evaluation Criteria

| Criterion group | Max points | Signs of a strong submission |
| --- | --- | --- |
| Scope and model | 20 | Complete assets, principals, data, flows, and assumptions |
| Applying STRIDE | 20 | Systematic questions, concrete scenarios, not label-only |
| Prioritization | 15 | Includes likelihood, impact, controls, and certainty level |
| Requirement quality | 25 | Clear commitments, right enforcement points, timing, and failure behavior |
| Verification and traceability | 15 | Connects tests, evidence, versions, and limits |
| Lifecycle and residual risk | 5 | Includes owners, open items, and re-review triggers |

Total points do not override fixing core issues. A submission covering all six letters yet allowing cross-organization access or ignoring worker permissions is still not ready for handover.

Threat count is not a safety metric. Ten duplicate scenarios are worth less than a concise set with clear harm paths, remediation requirements, and matching evidence.

## 13. Common Mistakes When Building a STRIDE Model

| Symptom | Problem | How to fix |
| --- | --- | --- |
| One generic attack name per letter | Lacks actors, assets, and path to harm | Write scenarios grounded in the system model |
| Trying to fill every cell | Creates fake or duplicate entries, obscuring priorities | Use questions for discovery; note non-applicability where warranted |
| Counting categories to rank risk | STRIDE is not a severity scale | Evaluate context, likelihood, and impact |
| Hypotheses reported as confirmed vulnerabilities | Wrong certainty level and decision basis | Separate knowns, assumptions, and verification tasks |
| Valid token means permissions are right | Confuses authentication with authorization | Check resource, organization, action, and state |
| TLS or encryption solves every category | Does not cover wrong permissions, service privileges, or missing audit | Map each control against specific harm paths |
| Having logs means full non-repudiation | Ignores origin, integrity, and attribution limits | Specify appropriate accountability capabilities |
| Internal system needs no analysis | Valid accounts, compromised services, and distinct admin domains still exist | Evaluate trust boundaries by privilege |
| Omitting queues, caches, and backups | Misses state, permission, and data changes off the main path | Follow full job and data lifecycles |
| Every solution is buying a tool | Unclear which protection behavior must be proven | Write requirements first, pick solutions second |
| Having a ticket means risk is reduced | Controls lack verified effectiveness | Separate current risk, target risk, and evidence |
| Risk acceptance marks a requirement passed | Hides gaps and may exceed authority | Report requirement status and acceptance decision separately |

## 14. Practice Approach and Handover Conditions

### 14.1. Steps to Execute Yourself

1. Summarize scope and business decisions of the problem statement.
2. List assets, principals, privileges, and undecided questions.
3. Draw the main-flow model; declare audit, temporary data, caches, and recovery.
4. Mark trust boundaries along with authoritative sources.
5. Use STRIDE to question each component, flow, and state transition.
6. Normalize scenarios, merging duplicates while keeping important variants.
7. Prioritize and rate certainty using explicit criteria.
8. Write requirements, enforcement points, and acceptance criteria for selected scenarios.
9. Design relevant positive, unauthorized, failure, boundary, and concurrency cases.
10. Build traceability, assign owners to open items, and document residual risks.
11. Change one assumption, such as adding direct downloads, and identify model and evidence updates required.

The exercise does not ask you to exploit a live service. The goal is to build a model, specifications, and a grounded verification plan; if performing separate hands-on testing, use permitted data and environments.

### 14.2. Handover Checkpoints

- Scope, assets, and assumptions are clearly recorded.
- Identity, business permissions, and technical privileges are distinguished.
- Data flows and trust boundaries suffice to explain each scenario.
- STRIDE categories are used accurately, not turned into risk scores.
- Scenarios include concrete preconditions, behaviors, and consequences.
- Existing controls are distinguished from plans and assumptions.
- Prioritization is justified, disclosing unknowns and certainty levels.
- Remediation requirements include scope, decision sources, timing, and failure behavior.
- Audit, temporary data, quotas, grants, and recovery are considered where relevant.
- Criteria, test cases, planned evidence, and version links exist.
- Gaps have owners; acceptance decisions have proper authority.
- Model update triggers exist when architecture, data, or evidence changes.

A STRIDE threat model is usable when readers understand what can cause harm, which controls address each path, and what evidence remains to be collected. A complete submission connects these answers to security requirements, design, testing, and operational accountability throughout the development lifecycle.
