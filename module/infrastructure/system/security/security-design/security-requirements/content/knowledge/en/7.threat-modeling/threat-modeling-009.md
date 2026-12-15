# Attack Path

## 1. What Is an Attack Path?

An **attack path** is a sequence of actions, conditions, and state transitions an actor can use to move from initial capabilities to an unwanted consequence.

For example, a low-privilege user submits a data-export request; the API omits object-level authorization checks; the worker uses service privileges to read out-of-scope data; the system then returns the file to the requester. That consequence can occur even when each component has its own authentication mechanism.

In threat modeling, attack paths answer:

> From their current position, what must an actor possess, do, and bypass to cause the consequence?

The goal is turning the answer into security requirements and verifiable evidence:

**Asset and consequence → initial capability → chain of conditions → choke point → requirement → verification.**

This lesson helps you:

- Distinguish attack paths from attack surfaces, data flows, and weakness lists.
- Model prerequisites, gained privileges, and alternative branches.
- Assess feasibility alongside assumptions lacking evidence.
- Select choke points and write requirements for authentication, authorization, data, logging, and recovery.
- Maintain the model as the system or privileges change.

System names, accounts, object IDs, and timeframes in this lesson are hypothetical. Described verification scenarios are for planning protection, not reports that tests were run.

## 2. Distinguishing Related Concepts

| Concept | Meaning | Example |
|---|---|---|
| Attack surface | Interfaces and interaction points open to influence | APIs, file upload flows, queues, admin routes |
| Attack vector | How an actor reaches or triggers a point | Sending requests using a low-privilege account |
| Weakness | Design, implementation, or operational condition enabling violation | API checks login only, lacking object-level permissions |
| Threat scenario | Description of actor, path, event, and consequence within scope | Tenant A user reads tenant B's records via export feature |
| Attack path | Concrete sequence of conditions and actions leading to goal | Out-of-scope request → worker broad read → file returned to wrong user |
| Attack tree | Decomposing a goal into sub-goals or conditions | Reaching goal via API-read branch or data-export branch |
| Attack graph | Representing states, capabilities, and multiple transitions | An intermediate capability reused across multiple distinct paths |
| DFD — data flow diagram | Describing which processes, stores, and entities data traverses | User → API → queue → worker → store |

A DFD provides architectural context. An attack path describes how an actor can combine components and privileges into a consequence. A data arrow in a DFD is not automatically an attack step.

### 2.1. One Weakness Is Not the Entire Path

"Worker has read permission across multiple tenants" is insufficient to conclude a user can grab another tenant's data. Determine:

- Can the user control the reference the worker uses?
- Is the request checked before queuing?
- Does the worker check business scope?
- Does the result reach the user?
- Does any control block the chain before consequences occur?

Broad service privileges may be functionally necessary. Risk arises when those privileges serve out-of-scope requests without proper controls.

### 2.2. Attack Paths Do Not Require Memory-Style Technical Bugs

Paths can emerge from:

- How permissions are granted and used.
- Ordering of checks in business logic.
- Assumptions between services.
- Stale state, duplicate job deliveries, or changed permissions.
- Data copies, download routes, and storage configs.
- Support or recovery workflows.

A system with zero findings from scanners can still harbor business-logic attack paths.

## 3. Components of an Attack Path

### 3.1. Goal and Consequence

Begin with a concrete consequence:

- Reading unauthorized data.
- Unauthorized modification of state or content.
- Gaining an ungranted privilege.
- Rendering business functions unresponsive.
- Deleting trails or corrupting audit data.

Define asset, scope, and occurrence criteria. "Getting the system hacked" is too broad to design controls or verify.

Better example:

> A tenant A user receives customer record contents belonging to tenant B via the report-export flow despite lacking permission to read that record.

### 3.2. Initial Capabilities

Record what the actor starts with:

| Attribute | Question |
|---|---|
| Identity | Unauthenticated, regular user, or privileged account? |
| Privileges | Which features and which data can they call? |
| Knowledge | Which object IDs, request structures, or resource addresses do they know? |
| Influence | Which parameters, file contents, jobs, or configs can they alter? |
| Environment | Which Internet, internal network, or operational tools can they reach? |
| Other conditions | Does it require a compromised account, a sharing link, or cross-system rights? |

Never start with a regular user and silently invoke admin capabilities mid-path. If a step needs new privileges, explain how they are obtained or record it as a separate prerequisite.

### 3.3. Prerequisites, Actions, and Attained States

Each step can be described in three parts:

> Given [current conditions and capabilities], the actor performs [action]. If [control is missing or ineffective], the system transitions to [new state or capability].

Example:

| Part | Content |
|---|---|
| Condition | User is signed in and knows a record ID from another tenant |
| Action | Submits an export request referencing that record |
| Assumed gap | API does not verify record permissions before creating the job |
| New state | Job containing out-of-scope reference is accepted |
| Required evidence | Controlled test with mock data and inspection of permission checkpoints |

An accepted job does not yet mean data was exposed. Later steps may still block or alter the outcome.

### 3.4. Trust Boundaries and Used Privileges

For each step, identify:

- Which boundary does data cross?
- Which sender attributes does the recipient trust?
- Do technical privileges differ from business permissions?
- Is an earlier decision still valid?
- Does returned data go to the right principal?

For example, the worker authenticates as a valid service yet still needs to know whether the initiator's request is permitted on that data.

### 3.5. Evidence Status

Distinguish at least:

| Status | Meaning |
|---|---|
| Hypothesis | Plausible chain of reasoning, critical conditions unverified |
| Partially verified | Some steps backed by evidence, others remain assumptions |
| Reproduced in scope | Sequence occurred under explicitly stated test conditions |
| Blocked at defined step | Evidence shows controls halt a required condition within tested scope |
| Obsolete | Architecture, privileges, or assumptions changed and require updating |

Never label a path proven feasible merely because individual weaknesses sound plausible. Likewise, never discard a hypothesis solely because no observations exist yet.

## 4. AND/OR Relationships and Timing Factors

### 4.1. AND Conditions

One path might require all of these conditions:

- Having a regular account.
- Knowing an out-of-scope object reference.
- API accepting the out-of-scope request.
- Worker failing to re-check permissions.
- Output delivered to the requester.

If one required condition is genuinely blocked, that path fails under the modeled assumptions. Check whether the actor has an alternate way to reach the same intermediate state.

### 4.2. OR Branches

The same goal might be reachable via:

- Direct API reads.
- Spawning a background job and downloading the file.
- Reading a copy via another storage route.

Blocking the API branch does not prove the goal is protected if the other two branches remain open. Trees or graphs depict alternatives and shared steps.

### 4.3. Ordering and Timing

Knowing conditions exist is not enough; sometimes they must occur in exact order or within a specific window.

Examples:

- Permission valid at request creation, revoked by worker execution.
- File reference stays the same while contents swap to another version.
- A canceled job is redelivered from the queue.
- Restoring old state makes expired files accessible again.

Attack paths must capture these state transitions instead of treating one initial check as sufficient for every later step.

### 4.4. Do Not Multiply Probabilities Arbitrarily

A multi-step path does not inherently carry low likelihood. Steps may be trivial, share a single flaw, or depend on one another.

For two events A and B:

**P(A and B) = P(A) × P(B | A).**

Never substitute P(B) for P(B | A) without grounds for independence. Never multiply ordinal scores across steps and interpret the product as success probability.

When data is lacking, document preconditions, difficulty, evidence, and uncertainty. Path feasibility and real-world incident frequency are distinct judgments.

## 5. Illustrative Scenario: Multi-Tenant Report Export Flow

### 5.1. Architecture and Scope

A customer-record platform serves multiple businesses. Each business is a tenant. Users can read records or request report exports. Export jobs execute asynchronously.

Key components:

| ID | Component | Role |
|---|---|---|
| E1 | Tenant A user | Holds valid account, permitted only on granted data scope |
| P1 | Record and export-request API | Authenticates, authorizes, and creates jobs |
| D1 | Queue | Holds pending jobs |
| P2 | Report export worker | Uses service identity to fetch data and generate files |
| D2 | Record store | Holds multi-tenant data |
| D3 | Report store | Stores generated files and related metadata |
| P3 | Report download API | Decides who receives file contents |

The design routes downloads through P3. Direct user access to D3 is not an intended feature; it still requires checking because configuration could err.

```mermaid
flowchart LR
    U["E1: User"] -->|"Read or export request"| A["P1: API"]
    A -->|"Job"| Q[("D1: Queue")]
    Q --> W["P2: Worker"]
    W -->|"Query"| DB[("D2: Records")]
    DB -->|"Data"| W
    W -->|"File and metadata"| O[("D3: Reports")]
    U -->|"Download request"| G["P3: Download API"]
    G -->|"Read file"| O
    O -->|"Content"| G
    G -->|"Result"| U
```

The diagram focuses on export and download flows. A full evaluation must add admin, log, backup, and relevant authentication steps.

### 5.2. Goal and Starting Point

Unwanted goal:

> Tenant B record contents reach a tenant A user who lacks permission to read that record.

Initial conditions for the examined path:

- User holds a tenant A account with export rights within their own scope.
- User knows a test record ID belonging to tenant B.
- No admin rights, queue edit rights, or direct storage read rights.
- Test IDs and data are pre-staged in a permitted environment.

Knowing record ID B is an explicit input condition, not a claim that all IDs are guessable. Unguessable IDs affect reachability yet must never replace authorization.

### 5.3. Path AP-02 Through Background Jobs

Hypotheses include these conditions:

- **H1:** P1 checks login without checking permissions on all objects requested for export.
- **H2:** P2 treats queued jobs as authoritative, using service rights to read references without checking initiator scope.
- **H3:** P3 checks only that the downloader created the job, not permissions on the data inside the file.

State sequence:

```mermaid
flowchart LR
    S0["S0: Account A and record ID B"] -->|"H1: Missing object check"| S1["S1: Out-of-scope job accepted"]
    S1 -->|"H2: Worker trusts job scope"| S2["S2: Data B read"]
    S2 -->|"Generate file for A's job"| S3["S3: File contains data B"]
    S3 -->|"H3: Download checks only creator"| G["Goal: A receives data B"]
```

Notably, steps can rely entirely on legitimate identities. Compromising the worker is unnecessary if the application induces the worker to execute out-of-scope requests.

H1, H2, and H3 are analytical hypotheses, not conclusions about any real system.

### 5.4. Step-by-Step Analysis

| Step | Condition and Action | Privilege or Assumption Exploited | Required Evidence |
|---|---|---|---|
| S0 → S1 | A sends request referencing record B | P1 may confuse feature access with data authorization | API contract, permission policy, object tests |
| S1 → S2 | Worker picks up job and queries B | Broad service privilege used instead of initiator scope | Job context creation, worker checks, query outcomes |
| S2 → S3 | Worker builds report tied to job creator | Job owner metadata may not reflect content permissions | File generation rules, source datasets, metadata |
| S3 → goal | A downloads requested file | P3 trusts job ownership as sufficient to read all file data | Download behavior, data policy, storage access paths |

Fixing H1 can block AP-02 under these assumptions. Still inspect alternate job-creation routes, post-check reference edits, or reuse of stale state.

### 5.5. Alternative Branches

| Path | Additional Capability or Condition | Conditions Leading to Consequence |
|---|---|---|
| AP-01: API read | Holds out-of-scope record reference | Read API fails to enforce tenant and object checks |
| AP-02: worker export | Authorized to invoke export and holds out-of-scope reference | Chain H1–H3 delivers data to requester |
| AP-03: report store read | Knows out-of-scope file location or holds relevant access path | Storage policy or download route allows reading outside designed permissions |

AP-03 has different prerequisites from AP-02. Never assume users inherently know file locations or have storage rights. Verify that condition or keep the path as a hypothesis.

If actual design uses temporary bearer download links, model that capability explicitly: who receives it, scope, lifetime, forwardability, and revocation. Never assume such routes are equivalent to P3.

## 6. Building and Verifying Attack Paths

### 6.1. Working Backward from the Consequence

Start from "A receives B's data," then ask:

1. Through which outputs can data reach A?
2. Which component can generate or return that output?
3. Which privileges does it use to fetch data?
4. Which data or references can A influence?
5. Which conditions must fail for the chain to complete?

Working backward uncovers both direct paths and routes through copies, reports, or background jobs.

### 6.2. Working Forward from Initial Capabilities

From account A, ask:

- Which interfaces are callable?
- Which fields or actions are controllable?
- Where does the recipient trust those inputs?
- After each step, what new capability or data appears?
- Is an unjustified privilege being assumed?

Combining both directions avoids paths that look plausible on paper yet fail to connect start to finish.

### 6.3. Recording Assumptions Alongside Evidence

A working table can include:

| ID | Assumption | Status | Verification Needed |
|---|---|---|---|
| A1 | A knows a record ID of B | Scenario input condition | Identify origin or use prepared mock reference |
| H1 | API accepts out-of-scope export scope | Unverified | Inspect enforcement point and rejection behavior |
| H2 | Worker trusts queue origin alone | Unverified | Cross-check job contract and runtime scope checks |
| H3 | Download API checks only job creator | Unverified | Cross-check content policy and download behavior |
| A2 | No path modifies jobs after checks | Unverified | Check queue permissions, metadata, and reference binding |

Never stitch evidence from different versions, environments, or configurations into one "reproduced" path. Conditions must align within the same concluded scope.

### 6.4. Reproducing the Full Chain and Verifying Choke Points

When authorized to verify, use test data and identities with clear expected outcomes:

- Create objects for A and B with distinct marker fields.
- Verify valid behavior to confirm normal operation.
- Test unauthorized steps and observe rejection points.
- Compare output payloads, not merely status codes.
- Verify logs and correlation IDs to see what truly happened.

One blocked step supports conclusions for that step and path under tested conditions. It does not prove every other branch or state is safe.

### 6.5. Assessing Priority

For each path, evaluate:

- How easily are initial conditions met?
- Does it need multiple independent privileges or just one regular account?
- Can it repeat or scale?
- Which data types, tenant counts, and business operations are impacted?
- Can it be detected and contained before consequences expand?
- How does uncertainty affect decisions?

A short path requiring very high privileges differs substantially from an easily executed longer path. Path length is not an independent risk metric.

If paths share weaknesses or dependencies, avoid treating them as independent events and summing probabilities or impacts arbitrarily.

## 7. Selecting Choke Points and Controls

### 7.1. Blocking a Required Condition

A **choke point** is a place capable of halting a necessary state transition along a path.

For AP-02:

- P1 checks export-scope permissions before queuing.
- P2 verifies delegation scope and current privileges before reading.
- P3 checks content-access permissions per policy.
- D3 restricts access paths per design.

These points reinforce each other. Avoid counting multiple checks that rely on the same untrusted metadata as independent layers.

### 7.2. Covering OR Branches

To prevent the goal across modeled paths, controls must break at least one necessary condition of every feasible path.

Examples:

| Path | Primary Choke Point | Gaps Requiring Continued Review |
|---|---|---|
| AP-01 | Tenant and object checks on all read APIs | Batch, search, expanded fields, read replicas |
| AP-02 | Scope binding at API and worker, download permission check | Permission changes, reference edits, duplicate deliveries, caches |
| AP-03 | Designed storage policies and download paths | Config drift, backups, admin rights, recovery |

Coverage claims apply strictly to reviewed goals, scope, and paths. Never claim no attack paths remain if output inventories or assumptions are incomplete.

### 7.3. Prevention, Detection, and Consequence Limitation

| Control Type | Potential Effect | Limits |
|---|---|---|
| Authorization | Blocks unauthorized state transitions | Must enforce on exact objects and every relevant path |
| Data minimization | Reduces volume or types of data in outputs | Does not fix unauthorized users still receiving data |
| Rate and resource limits | Slows scaling or availability impact | Does not replace permission checks |
| Logging and alerting | Aids recognizing and investigating active paths | Needs coverage and real operational response |
| Revocation and expiry | Shrinks time stale capabilities remain usable | Must cover existing sessions, tokens, files, and jobs |
| Recovery | Repairs some integrity and availability harm | Cannot retract already-disclosed data |

Reducing impact differs from cutting the path. If a control merely shrinks consequences, keep the path tracked and assess residual risk.

## 8. Translating Attack Paths into Security Requirements

A requirement can use this structure:

> For [path, step, and data], when [condition], [component] must [behavior]. Scope or limits are [objects, fields, time]. Evidence includes [outputs]. Passes when [observed result].

The requirements below fit the illustrative scenario. Timeframes must be evaluated before real deployment.

### 8.1. Identity and Data Permissions

**AP-ID-01 — Identity from Verified Sources.** P1 and P3 must verify sessions or credentials per selected protocol. Tenant, role, and permissions used in decisions must come from authoritative server-side sources; caller-sent parameters never constitute sole authorization grounds.

**Verification:** test missing sessions, expired sessions, wrong audiences, and tampered tenant or role values. Never create jobs or return data when conditions fail.

**AP-OBJ-01 — Action- and Object-Level Authorization.** Every read or export-creation API must check permissions across tenant, object set, and action. Holding permission to invoke export does not imply permission to read all data specified in filters.

**Verification:** test account A against object A, object B, and mixed A–B sets across single, batch, search, and field-expansion APIs. Contracts must define handling of partial out-of-scope requests without returning out-of-scope data.

### 8.2. Job Scope and File Contents

**AP-JOB-01 — Worker Delegation Context.** Jobs must bind initiator, tenant, action, object set, field set, required version, job ID, and expiration. Only designated identities may create or modify jobs. P2 must verify context and current permissions at execution time.

Service privileges must not expand business scope. Invalid, expired, or under-privileged references must fail per defined states.

**Verification:** test wrong tenants, broadened filters post-check, tampered references, unauthorized message sources, and duplicate deliveries. Confirm zero out-of-scope outputs or invalid state overwrites.

**AP-DATA-01 — Binding Output to Permitted Actual Data.** P2 includes only approved fields and objects in generated files. File scope metadata must reflect actually generated data, including joined or related records, rather than blindly copying requester-asserted scope. Only authorized components may edit this metadata.

**Verification:** compare file contents against permissions and metadata; test newly added fields, cross-tenant relational data, and storage schema changes. Unapproved fields must never auto-enter outputs.

### 8.3. Download Permissions and Storage Paths

**AP-DOWN-01 — Content Permissions at Download.** P3 must check identity, tenant, job validity, and permission to receive the file's data scope per current policy. Being job creator alone is insufficient. If a file contains out-of-scope portions, this design denies downloading it; generating narrowed versions requires a separate valid workflow.

**Verification:** test downloads by another user, another tenant, changed permissions, and invalid metadata. Inspect returned content, not just UI status.

**AP-STORE-01 — Storage Creates No Bypass Paths.** D3 must deny direct user and public access per chosen design. Identities for P2 and P3 hold only needed permissions; admin privileges are separately governed and audited.

**Verification:** test prepared user, worker, and download API identities; inspect store policies, backups, and admin permissions. Results on P3 alone do not prove AP-03 is blocked.

### 8.4. Permission Changes and Observable Evidence

**AP-REV-01 — Bounding Old Rights for New Actions.** Within at most 5 minutes of the authorization system receiving a valid revocation decision, the system must not start new jobs or accept new downloads under revoked rights, including via old sessions, tokens, or cached permissions.

This scenario permits an already-accepted download to finish within initial bounds; in-flight data exposure risk must enter residual risk decisions. Never cite this requirement to claim downloaded copies can be retracted from recipients.

**Verification:** revoke while jobs sit queued and after files exist; attempt new downloads with old sessions past 5 minutes. Record decision intake timestamps, cache TTLs, and behavior of in-progress downloads.

**AP-LOG-01 — Tracing Security-Relevant Steps.** Accepting or denying requests, creating or rejecting jobs, creating files, and downloading must emit events with correlation ID, identity, authoritative tenant, action, relevant object, timestamp, outcome, and policy version where relevant.

Never log tokens, full records, or report files. Log write, read, edit, and delete permissions must follow assigned controls.

**Verification:** produce synthetic valid, unauthorized, and error event chains; verify step correlation. Confirm sensitive data is not copied and operational accounts lack out-of-scope log-edit rights.

### 8.5. Recovery Without Recreating Old Paths

**AP-REC-01 — Reconciling Current State on Recovery.** Before reopening reports or running jobs from an old backup, reconcile authoritative policy sources for tenants, permissions, revocations, cancellations, and expirations. Without sufficient basis, never auto-open access or rerun old state.

**Verification:** restore a backup predating revocation or cancellation; test old sessions, old jobs, and old download routes with mock data. Document state sources used for reconciliation and opening conditions.

## 9. Planning Verification and Evidence

### 9.1. Path–Requirement–Verification Matrix

| Path or Variant | Related Requirements | Results to Observe |
|---|---|---|
| AP-01: direct API read of B via account A | AP-ID-01, AP-OBJ-01 | Zero unauthorized data across in-scope APIs |
| AP-02: export request containing object B | AP-OBJ-01, AP-JOB-01 | Blocked per contract prior to out-of-scope output |
| AP-02: post-check reference tampering | AP-JOB-01, AP-DATA-01 | Worker rejects expanded or invalid scope |
| AP-02: file contents mismatch metadata | AP-DATA-01, AP-DOWN-01 | Bad metadata never authorizes downloading out-of-scope data |
| AP-02: revoked while queued or pre-download | AP-REV-01 | New actions blocked within defined bound |
| AP-03: direct storage access | AP-STORE-01 | Users cannot read files via undesigned paths |
| Chain across API, worker, and download | AP-LOG-01 | Linked events without unnecessary source content |
| Path reappearing post-recovery | AP-REC-01 | Stale state restores neither unlawful rights nor jobs |

This table is a plan, not passing evidence. Add initial conditions, test data, actual outcomes, and limitations once executed.

### 9.2. Verifying Both Valid and Denied Behavior

A mechanism rejecting everything blocks unauthorized paths yet fails business needs. Verify:

- Authorized users receive their exact data.
- Unauthorized users fail at the exact checkpoint.
- Out-of-scope data never appears in errors or auxiliary info.
- Permission shifts and dependency faults never create default-allow branches.
- Outcomes remain accurate across committed paths and states.

Unit tests verify local logic. Multi-service paths typically require integration and real-config evidence. High-impact paths may need independent review and deeper threat-based testing.

### 9.3. Recording Conclusions Within Exact Scope

Evidence should specify:

- Path ID and model version.
- Starting point, data, roles, and tenants tested.
- Application, policy, config, and environment versions.
- Tested steps and observed choke points.
- Discrepancies, unverified assumptions, and untested paths.
- Executor, reviewer, and next decisions.

"Reproduced AP-02" proves the chain under tested conditions. "AP-02 blocked at worker" does not prove AP-01 and AP-03 are blocked too.

Never turn a test-case pass percentage into a promise of zero remaining attack paths. Scope completeness and assumption quality require separate justification.

## 10. Managing Attack Paths and Residual Risk

### 10.1. Minimum Record

An attack path record can contain:

```text
Path ID:
Goal and asset:
Scope, version, and assessment window:
Actor and initial capabilities:
Prerequisites:
Sequence of actions and states:
Trust boundaries:
Step-by-step assumptions and evidence:
Alternative paths or shared steps:
Choke points and requirements:
Verification plan:
Results, limits, and residual risk:
Owner, assignee, and review timing:
```

Records may expose weaknesses or sensitive privileges, so restrict access and omit live secrets.

### 10.2. Distinguishing Blocking Paths from Accepting Risk

If a path remains feasible yet authorized governance accepts it under defined conditions and expiration, keep the technical conclusion accurate for that path.

Accepting risk does not turn a failed test into a pass. Similarly, delegating operations to a vendor does not cut a path if data and permissions still combine the same way.

After treatment, reassess control effect:

- Which paths are no longer feasible within verified scope?
- Which paths are merely harder or lower impact?
- Which paths still lack evidence?
- Which consequences still need authorized decisions?

### 10.3. When to Update

Re-examine when:

- New APIs, data fields, outputs, or copies appear.
- Roles, tenants, identities, or service privileges change.
- Queues, retry logic, or concurrency handling change.
- Download paths, sharing, or admin tools are added.
- Revocation, caching, or expiration policies change.
- Providers, storage configs, or recovery methods change.
- Incidents or evidence refute earlier assumptions.

Removing a control or adding a new path can reconnect previously blocked states. Tie models to change management and release checks.

## 11. Common Mistakes

| Mistake | Consequence | Correction |
|---|---|---|
| Listing weaknesses and calling it an attack path | Unclear whether steps connect to consequence | Record preconditions, actions, and post-step states |
| Ignoring initial capabilities | Path uses privileges the actor lacks | State or model how capability is gained |
| Equating object ID knowledge with permission | Skips business access checks | Separate reference from authority |
| Assuming auth blocks every path | Valid accounts still cross scope | Check permissions on actions and data |
| Assuming broad worker rights validate all jobs | Service executes out-of-scope requests for callers | Bind context and check at runtime |
| Closing entire goal after blocking one branch | OR branches remain feasible | Assess all outputs and alternate paths in scope |
| Assuming many steps mean low likelihood | Ignores ease of steps and dependencies | Assess actual conditions, not just length |
| Multiplying step scores into probability | Unfounded results | Use proper models or record qualitative reasoning and uncertainty |
| Substituting rate limits for authorization | Data still leaks in few requests | Keep permission checks as primary choke points |
| Treating logs as having prevented harm | No timely preventive or response action | State exact detection role and response time |
| Testing only status codes | Misses data in payloads or files | Inspect content and relevant fields |
| Assuming backups erase disclosure impact | Confuses recovery with retracting leaked info | Assess confidentiality, integrity, and availability separately |
| Reusing old results for new architecture | Previously blocked paths may reopen | Perform impact analysis and re-verify |
| Treating risk acceptance as a fixed path | Technical record falsifies reality | Keep feasibility conclusions and governance decisions distinct |

## 12. Practical Exercise

A support portal has a record-reading API, file download feature, and report-generation worker. Each record belongs to a tenant. Users may switch assigned teams while reports sit queued.

Perform the following:

1. Pick one concrete unauthorized-read consequence.
2. Identify initial capabilities, including known references and unheld privileges.
3. Draw one path via API and one via worker, recording conditions at each step.
4. Show AND relations within each path and OR relations across paths.
5. Mark unverified assumptions; never assume they occurred.
6. Choose choke points for each path and explain shared steps.
7. Write verifiable requirements for object permissions, job context, file downloads, and logging.
8. Add variants for permission revocation, duplicate deliveries, or restoring stale state.
9. Build a path–requirement–evidence matrix and record residual risk.

Self-check:

- Does any step use privileges the actor has not gained?
- Are conditions for knowing IDs or having download paths stated clearly?
- Does a control truly break a necessary condition, or merely reduce impact?
- When one branch is blocked, does an alternate path still reach the goal?
- Do conclusions stay within tested evidence and scope?

Attack paths reveal how consequences emerge from combinations of data, privileges, and states. When chains are modeled clearly, teams place controls accurately, write concrete requirements, and prove which parts of a path are blocked.
