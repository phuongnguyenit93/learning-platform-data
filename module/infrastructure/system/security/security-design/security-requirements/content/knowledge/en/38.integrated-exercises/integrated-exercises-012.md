# Integrated Practice: Writing Security Acceptance Criteria

## 1. Objectives and Deliverables

**Security acceptance criteria** describe observable conditions required to accept a protective behavior or property within a defined scope. They bridge security requirements with test design, evidence, and handover decisions.

A sentence like "the report export feature must be secure" does not state who may export, which data may be returned, what happens when permissions change, or what the system must do when controls fail. Good criteria must be clear enough for implementers and verifiers to reach grounded conclusions together.

The practice submission includes:

1. Scope, decision sources, assumptions, and open questions.
2. Security requirements with IDs, versions, and related risks.
3. Criteria covering valid, out-of-scope, boundary, failure, and state-change paths.
4. Test data, expected-outcome sources, and verification methods.
5. Matrix linking to enforcement points, test cases, and evidence.
6. Rules for concluding pass, insufficient evidence, or fail within scope.
7. Accountable owners, release conditions, and residual risks.

Learners should draft an initial version before viewing the samples. Durations, quotas, data fields, and response codes in the exercise are illustrative decisions, not universal thresholds or contracts for every application.

## 2. Problem Statement and Business Decisions

### 2.1. System Under Consideration

The learning platform serves multiple organizations. Organization admins and assigned instructors may request progress reports. The API ingests requests, a queue dispatches jobs, a worker creates files, and a download gateway serves content.

Support staff may receive read grants for one cohort under separate approval; grants do not confer report-export rights. Each person may hold different roles across organizations. Logging in does not automatically grant access to all data.

Exercise scope covers creating, processing, viewing status, downloading reports, using support grants, audit logging, and related recovery. Test data must include at least two organizations and real existing resources outside each principal's permissions.

### 2.2. Finalized Rules Used as Expected-Outcome Sources

| Item | Exercise decision |
| --- | --- |
| Report creation rights | Admin of the right organization or instructor within assigned cohort scope |
| Status view and download rights | Only the original requester, while still holding sufficient export permissions for the report scope |
| Owning organization source | System-managed relationships, not caller-sent fields alone |
| MFA freshness at job creation | Verified proof aged 0 to 5 minutes, inclusive of 5 minutes |
| Support grants | Exact person, cohort, action, and approval; max 30 minutes; valid when `startsAt <= now < expiresAt` |
| Active revocation | All new download requests reflect changes within at most 60 seconds from when the permission source records success |
| Incomplete jobs | Includes queued and processing; maximum 3 jobs per organization |
| Report field set | Only `learnerId`, `displayName`, `cohortId`, `progressPercent` |
| Output size | Report content serialized to UTF-8, prior to storage encryption, at most 1,048,576 bytes |
| Audit before content delivery | Allow decision must be durably written per contract before the first protected content byte |
| Illustrative recovery target | Essential business functions within 2 hours from declaring recovery start; data point no older than 15 minutes before disruption in the selected scenario |

MFA is checked at job-creation intake in this exercise. The worker must not assume every job remains permission-valid forever; it must check business conditions per dedicated requirements. Conversely, do not add an interactive MFA prompt in the worker if policy does not require one.

The 60-second limit applies to active revocation and is never added onto natural grant expiration. Sessions, resource permissions, and MFA proof are distinct conditions.

### 2.3. Sample Response Contract

| Scenario | Selected response |
| --- | --- |
| Missing or invalid identity | HTTP 401, with no report metadata |
| Authenticated yet lacking permission to create requested report | HTTP 403, code `ACTION_NOT_ALLOWED` |
| Missing MFA level or freshness for create operation | HTTP 403, code `REAUTHENTICATION_REQUIRED` |
| Viewing or downloading non-existent or out-of-scope resource | HTTP 404, same public code `RESOURCE_UNAVAILABLE` |
| Exceeding incomplete-job quota | HTTP 429, code `EXPORT_LIMIT_REACHED` |
| Unable to verify mandatory dependency or pre-download audit condition | HTTP 503, returns no protected content |

This is the exercise contract, not a conclusion that all APIs must use identical codes. Status codes are only part of criteria: content, state, side effects, and events must still be checked.

When multiple errors occur simultaneously, processing order and disclosable data rules must be decided. Suites should isolate individual conditions before testing combinations so verdicts are not masked by another error branch.

## 3. Distinguishing Requirements, Criteria, Tests, and Release Gates

| Object | Question it answers | Example |
| --- | --- | --- |
| Security requirement | Which mandatory protection property must hold? | Only appropriately authorized principals may download the right report |
| Acceptance criterion | Which observable condition proves the requirement is met in scope? | User A using real report ID of B is denied and receives no content |
| Test case | What concrete setup, action, and observation occur? | Create U_A, report R_B, call download point directly, and inspect stores and audit |
| Assertion | Concrete comparison within a check | Status 404, zero report-content bytes in response |
| Definition of done | Which outputs and evidence must be handed over? | Implemented within scope, criteria verified, gaps owned |
| Release condition | Which unmet items must block or require authorized decision? | Do not release download paths violating organization boundaries |

One criterion may require multiple tests. One test may also supply evidence for multiple criteria if what is verified is clearly recorded. Never force every relation into one-to-one.

"Used an authorization library" is design or implementation info. It does not replace behavioral criteria. "Wrote tests" also fails to state whether tests ran, covered the right paths, and produced valid outcomes.

## 4. Formula for Writing Conclusive Criteria

### 4.1. Essential Components

A criterion should specify:

1. Related requirement and protection goal.
2. Principal, resource, and permission relationship.
3. Initial state, data, and boundary conditions.
4. Triggering action or event.
5. Enforcement point and evaluation timing.
6. Mandatory outcomes, prohibited disclosures, and side effects.
7. Measurement anchors, units, limits, or comparison rules.
8. Appropriate verification method and evidence.

You need not cram every fixture detail into one criterion sentence. Use decision tables, policy docs, and linked test cases as long as verifiers can trace the expected-outcome source.

### 4.2. Use Given–When–Then Where Appropriate

```text
Given:
  Defined principal, permissions, data, and state.

When:
  A specific action or state change occurs.

Then:
  The system produces observable outcomes within clear scope and limits;
  prohibited side effects or disclosures do not appear.
```

Formatting alone does not make content good. "Given a secure system, when used, then it is not hacked" still lacks verifiable conditions.

For multi-branch permissions or time boundaries, decision tables may be clearer than repetitive prose. For recovery, describe drills and business completion conditions rather than one API response.

### 4.3. Have an Independent Source for Expected Outcomes

Outcomes must derive from confirmed business decisions, requirements, and policies—never from current system behavior as the standard. If the system currently returns B's data to A, never change expectations to allow just to make tests green.

If unknown whether historical permissions stay valid after unassignment, record the question and decision-maker. Do not assume it is an implementation bug or open permissions for testing convenience.

### 4.4. Write Narrow Enough Clauses to Pinpoint What Failed

A bundled sentence like "strong auth, full logs, and fast recovery" must split into distinct commitments. If only part is verified, whole-sentence status becomes unclear and prone to premature closure.

However, do not split so fine that end-to-end goals vanish. Testing a time-comparison helper function does not replace revocation requirements across all content-delivery points.

## 5. From Risks to Requirements and Criteria

### 5.1. Starter Matrix

| Risk | Illustrative requirement | Criteria groups needed |
| --- | --- | --- |
| R-01: improper identity or auth proof | SR-AUTH-01 | Valid, missing, invalid, expired, future-dated, and verification failure |
| R-02: reading or processing unauthorized data | SR-AZ-01 | Valid rights, cross-org, same-org missing relation, forged attributes |
| R-03: stale permissions remain effective | SR-REV-01 | Revocation, caches, stale jobs, old download paths, and time boundaries |
| R-04: data leaked via responses, temp copies, errors | SR-DATA-01 | Allowed fields, sizes, stored data, and non-publication on error |
| R-05: quota exceedance harms other orgs | SR-QUOTA-01 | Final slot, concurrency, retries, failures, and slot release |
| R-06: wrong or lost audit semantics | SR-AUD-01 | Durable writes, semantics, failures, duplicates, and prohibited data |
| R-07: recovery loses data or reopens permissions | SR-REC-01 | Accurate recovery point, duration, keys, configs, and current rights |

Identifiers are internal to this exercise. Where real standards or contracts apply, reference exact versions and conditions rather than arbitrarily attaching everything to one external ID.

### 5.2. Design and Verification Chain

```mermaid
flowchart LR
    R["Risks and protection goals"] --> S["Scoped requirements"]
    S --> A["Acceptance criteria"]
    A --> T["Test cases or assessment methods"]
    T --> E["Versioned evidence"]
    E --> V["Conclusions and decisions"]
    D["Architecture and states"] --> A
    V --> R
```

Criteria must follow where requirements enforce: API, worker, download gateway, stores, key service, or recovery procedures. A UI rejecting a button click does not prove the API or direct paths reject too.

### 5.3. Required Classes of Test Data

Prepare a report initiator, a peer in the same organization, a user in another organization, correctly and incorrectly assigned instructors, support staff with grants, and service identities. Keep independent permissions distinct so an expired grant is not confused with another active right.

Create real resources in both organizations, reports owned by peers in the same organization, and data containing out-of-scope fields. Fixtures must distinguish non-existent from existing-yet-unauthorized.

Real data or real secrets are unnecessary. Test data may carry identifiable markers to catch leaks, without turning markers into product permission-bypass backdoors.

## 6. Writing Criteria for Authentication and Time Boundaries

### AC-AUTH-01 — Valid Creation Path

**Given:** U holds export permissions in scope; valid identity proof, right MFA level, completed 4 minutes before API intake.

**When:** U calls the job-creation API directly.

**Then:** when all other conditions hold, the API creates the exact job binding U, organization, and data scope. Testers inspect state, queue message, and matching audit—not just response codes.

Do not design this case so another condition like quota exhaustion masks the success path under test.

### AC-AUTH-02 — Missing or Invalid Credentials

For the same request with invalid identity, the API returns 401 per contract, creating no unintended jobs or download paths. With valid identity lacking MFA level or freshness, it returns 403 and `REAUTHENTICATION_REQUIRED`, executing no job.

Evidence must distinguish the identity branch from the authentication-level branch. Never let a UI-sent attribute replace server-verified results.

### AC-AUTH-03 — MFA Age at Boundaries

| Proof age per authoritative time | Freshness condition result |
| --- | --- |
| Negative, outside allowed skew policy | Invalid; not treated as "brand new" |
| 0 | Satisfies age condition |
| 5 minutes minus one resolution unit | Satisfies |
| Exactly 5 minutes | Satisfies |
| 5 minutes plus one resolution unit | Fails |

Meeting age does not suffice if identity, MFA level, or permissions fail. Adjacent units must follow contract resolution, never an arbitrary epsilon.

Use a controllable clock at the right layer for exact checking. At integration, verify time sources, conversions, and actual check points.

### AC-AUTH-04 — Mandatory Dependency Unverifiable

If the API cannot verify mandatory data from finalized sources, return 503 per contract and do not proceed via a client-side confirmation flag. Error paths contain no tokens, credentials, or report contents.

A timeout does not prove invalid identity; operational states and security outcomes must stay distinct even though neither permits creating jobs here.

### AC-TIME-01 — Support Grants at Validity Boundaries

```text
Given:
  - Grant G for U, matching cohort and read action.
  - G is valid when startsAt <= now < expiresAt.
  - U holds no other independent permission path for the tested action.

When:
  - U requests the action before, at, and after the boundaries.

Then:
  - Before startsAt: denied under G.
  - Exactly at startsAt: may allow if other conditions hold.
  - Exactly at expiresAt and thereafter: denied under G.
  - Do not add revocation-propagation limits onto G's duration.
```

Test wrong cohort, wrong action, and grants lacking valid approval too. A read grant confers no export rights merely because the user just completed MFA.

## 7. Writing Criteria for Authorization and Side Effects

### AC-AZ-01 — Maintain Organization Boundaries

**Given:** U_A holds export rights in A yet none in B; R_B is a real existing report in B.

**When:** U_A uses R_B's ID to view status or download across every in-scope endpoint.

**Then:** return 404 and `RESOURCE_UNAVAILABLE`; response includes no report content, learner names, or out-of-contract metadata. Create no URLs or unauthorized readable copies.

Verify identical public contract output as for non-existent resources. This does not automatically promise identical absolute response times; if timing-channel protections are needed, specify dedicated scope and methods.

### AC-AZ-02 — Same Organization Is Insufficient

For U other than the initiator within A who holds their own export rights, viewing or downloading another person's R_A remains denied per finalized rules.

For instructors, creating reports for assigned cohorts succeeds; switching to a real unassigned cohort must deny with `ACTION_NOT_ALLOWED`. Identical role names do not substitute for resource relationships.

This is the sample product rule. If the business decides to share reports, update source requirements and criteria on solid grounds rather than adjusting expectations to match code.

### AC-AZ-03 — Do Not Trust Caller-Asserted Security Attributes

When callers alter `tenantId`, `requesterId`, owner, or cohort scope in submitted payloads, the server must never use those fields as permission bases contradicting managed relationships.

Test data needs distinct organizations, cohorts, and principals to catch checks that only compare two caller-controlled fields. Denial outcomes must observe stores, jobs, and files—not front-end responses alone.

If an API permits updating a security attribute, that action needs a dedicated policy. Never assume every object field is writable via a generic update endpoint.

### AC-AZ-04 — Lists, Search, and Caches Preserve Boundaries

List results, subsequent pages, and search contain permitted records only. Counts or aggregate summaries must also not disclose outside the feature contract.

Warm caches with an authorized user, then access as an unauthorized user or another organization. Never return the previous principal's data or allow decision. Permission-affecting attributes and expiration marks must align with design.

A clean first page does not prove subsequent pages or export paths are clean. List enforcement points in criteria or scope matrices.

### AC-AZ-05 — Rejected Requests Create No Unauthorized Business Effects

No new jobs, downloadable files, permission changes, or notifications holding out-of-scope data arise from rejected requests. Denial audit events and specified protective effects remain allowed.

Do not write "must alter no data whatsoever" if the system must record audits or protective rate counters. Name the prohibited effects precisely so criteria stay self-consistent.

For bulk operations, decide all-or-nothing vs. partial semantics before writing cases. Submissions must not treat a generic error response as sufficient if several unauthorized items were modified.

## 8. Writing Criteria for Background Jobs and Revocation

### AC-JOB-01 — Permissions at Worker Execution Time

```text
Given:
  - U creates a valid job for A.
  - The job is held in queued state.
  - U's export permission is revoked at the authoritative source.
  - The effective deadline specified by execution requirements has elapsed.

When:
  - The worker is allowed to resume processing.

Then:
  - Worker does not use broad technical rights to read or publish out of scope.
  - Job reaches a specified state, never falsely marked completed.
  - No unauthorized downloadable file is published.
  - Trail still links U, A, job, and worker identity.
```

This case needs a proper synchronization point or test-environment control. Sleeping randomly and hoping the worker hasn't run yet creates no reliable evidence on state transitions.

### AC-JOB-02 — Message Mismatches Job Record

When a message has wrong organization, initiator, or scope compared to the system-managed job record, the worker must never execute according to tampered fields. Per contract, it rejects, quarantines, or fails the job without publishing a successful report.

Keep technical rights and business permissions separate in evidence. A worker account capable of reading all database rows is no justification for executing arbitrary queue requests.

### AC-REV-01 — Revocation Effect on All New Download Requests

Let T0 be when the permission source records revocation success. Test targets must include the download gateway, caches, and all confirmed content-delivery paths.

| New download request timing | Result to evaluate |
| --- | --- |
| Before T0 + 60 seconds | May reject early; system is not required to keep allowing |
| Exactly T0 + 60 seconds | Must reject when permissions are no longer valid |
| After T0 + 60 seconds | Continues rejecting; never revived by caches or retries |

Start time is not when the UI changes color or when a tester submits a command without knowing it recorded. End time is not merely when the permission database updates; evaluate at content-delivery points.

If architecture adds direct URLs, add them to scope. Never keep criteria calling only the main API to avoid noticing stale paths still serving data.

### AC-REV-02 — Scope of Open Streams and Downloaded Data

New-download requirements do not automatically specify whether in-flight streams must abort. If the business requires interruption, write separate criteria stating check timing, bytes already sent, and intervention limits.

Never write a criterion saying "after revocation nobody retains downloaded data". Server-side permission changes cannot reclaim plaintext that already left the system.

### AC-JOB-03 — Retries Do Not Revive Permissions

Retried jobs or operations must evaluate against current conditions at requirement-specified timing. State recorded pre-revocation creates no permanent permission for subsequent runs.

Observe operation IDs, states, files, and publication outcomes. Verify no cross-org report or unauthorized download path is created when retrying after lost responses.

## 9. Writing Criteria for Data, Sizes, and Quotas

### AC-DATA-01 — Exact Field Set, Not Just Exact Records

For valid principals, reports contain only `learnerId`, `displayName`, `cohortId`, and `progressPercent` per finalized formats. Internal notes, credentials, and support metadata never appear via field selection, nested objects, or error paths.

Prepare test data with clearly recognizable forbidden fields. Inspect the actually downloadable content, not just intermediate response models. If another API accesses the same data, clarify which scope is evaluated.

### AC-DATA-02 — Size Measured at the Right Layer

Let B be 1,048,576 bytes of UTF-8 content after report serialization, before storage encryption. Protocol framing and cryptographic overhead must not be miscounted inside B.

| Size at defined layer | Outcome |
| --- | --- |
| B - 1 | Publishable if other conditions pass |
| B | Publishable |
| B + 1 | Job does not publish report; failure status `REPORT_TOO_LARGE` |

Use data with multi-byte characters to ensure character counts aren't confused with byte counts. When streaming output, vary chunking while keeping identical content; total size enforcement must remain consistent.

At B + 1, inspect temp files, metadata, download permissions, and quotas. Returning the right error code while leaving a readable file fails. Failures must not dump the entire oversized payload into logs for "debugging".

### AC-DATA-03 — Stored Data Protection and Cryptographic Failures

In-scope files and copies must meet cryptographic, read-permission, and lifecycle policies referenced by version. Concrete criteria must bind to enforcement locations rather than saying "encrypted".

For instance, when an identity lacks read or key-usage permissions, it obtains no plaintext via checked paths. When integrity verification fails or key dependencies fail, the system publishes no invalid content and never falls back to plaintext storage out of policy.

Passing an encrypt-then-decrypt check does not prove permissions are right. Not finding a plaintext string in one sample also does not prove every copy is protected.

### AC-QUOTA-01 — Final Slot with One Request

When A has 2 queued or processing jobs, one valid request is accepted, bringing total to 3. At 3, new requests reject with 429 and `EXPORT_LIMIT_REACHED`, creating no fourth active job.

Definitions of queued and processing must align between counters and data. Ready files do not stay in the incomplete-job count if policy excludes them, yet keep their own retention lifecycles.

### AC-QUOTA-02 — Two Requests Racing for the Third Slot

Set A to 2 jobs, then synchronize two new requests competing for one slot. Under exercise rules, only one extra request succeeds; the other hits the limit. Incomplete jobs must not exceed 3 due to separated check-and-reserve logic.

Use two distinct business operations. Using the same idempotent operation ID could return two responses for one job, which is a different case needing its own contract.

Upon failure or allowed cancellation, slots release exactly once. Failures between record creation, slot reservation, and message dispatch must leave neither usable out-of-limit jobs nor unexplained phantom slots.

### AC-QUOTA-03 — Per-Organization Isolation

A hitting quota must not consume B's own quota when B meets acceptance conditions. If goals also require physical resource fairness, add dedicated load, blast-radius, and measurement criteria; job-count limits alone do not prove processing fairness.

## 10. Writing Criteria for Semantically Accurate Audit

### AC-AUD-01 — Linking the Action Chain

In-catalog creations, processing, publication, content delivery, and denials must emit events matching finalized schemas, correlating initiator, executing identity, organization, resource, action, outcome, timestamp, and correlation ID.

Evidence must connect chains across API, worker, and download gateway. Recording only a service account does not identify who requested the business action.

Zero tokens, access-capable session IDs, keys, or report contents in audit and errors. Investigative IDs still require appropriate read permissions rather than becoming public data.

### AC-AUD-02 — Durable Write Before First Protected Byte

```text
Given:
  - U qualifies to download the report.
  - Download gateway must durably write the allow decision before serving content.

When:
  - The audit channel rejects, times out, or lacks required durable acknowledgment.

Then:
  - Do not begin sending protected content.
  - Return contracted error; report no false success.
  - Emit operational signal via designed path if component remains able to report.
  - Records do not automatically interpret a timeout as confirmed unwritten.
```

Durable acknowledgment points and failure models require definition in requirements. Calling a send function or writing to memory does not automatically satisfy this.

### AC-AUD-03 — Report No Effects Beyond What Occurred

Release-allow decisions must not be interpreted as the recipient finished downloading. Transfer observations must record only what the server actually knows; processes may crash after partial bytes yet before writing completion outcomes.

For grant changes in the database, if the design uses transactions with outboxes, test that rollbacks emit no fake commit events and commits lack no corresponding outbox records in the finalized model.

Do not use pre-transaction intent events to prove effects happened. When identical events redeliver after lost responses, preserve IDs and deduplicate per contract rather than counting as two actions.

### AC-AUD-04 — No Silent Loss of Observability

If emitters, relays, or search stores fail commitments, failure signals must fire per policy. Process-alive metrics alone do not prove end-to-end events flow properly.

A "fast alert" requirement needs conditions, start marks, deadlines, destinations, and actions. If those parameters remain undecided, mark criteria unready rather than hardcoding values in test code.

## 11. Writing Criteria for Recovery and Safe Reopening

### AC-REC-01 — Measuring Exact Functionality and Timestamps

In the chosen primary-store-loss scenario, set T_start when authorized personnel declare recovery started. Completion is recorded only when essential functions work and pass data, key, identity, config, and authorization checks.

If completion is no later than T_start + 2 hours, the timing portion passes. Starting processes without decrypting or enforcing permissions properly is not completion.

Do not report 2 hours as total outage duration if detection, triage, and decision windows preceded T_start. Those windows need separate milestones and requirements.

### AC-REC-02 — Recovery Point Within Limits

Let T_incident be the scenario-defined disruption mark. Valid recovered data points must be no older than 15 minutes before that mark under finalized business definitions.

Inspect recognizable data near the recovery point, not merely backup filenames or creation times. If a newer backup already holds malicious changes, never select it solely to hit target numbers.

One successful drill does not prove all loss scenarios pass. Record covered incident types, data, and dependencies.

### AC-REC-03 — Old Permissions Do Not Revive

**Given:** a backup taken before U's permissions were revoked or grant G expired.

**When:** recovering and preparing to reopen data-serving functions.

**Then:** current sources and time conditions are reconciled per design; U or G must not serve data against current state. Unverifiable paths must be denied or disabled per requirements.

Never relax service or user permissions just to verify data readability. Availability recovery and secure recovery must be evaluated together.

### AC-REC-04 — Record What Failed

If keys are lost, metadata is missing, or time exceeds limits, results must reflect failures or blocks. Never mark pass simply because data appeared in storage while unusable under finalized conditions.

Decisions for limited reopening or risk acceptance, if allowed, require separate authorized records. They never turn a failed drill into a success.

## 12. Organizing Verification Cases and Evidence

### 12.1. Choosing Methods Matching Commitments

| Criterion type | Suitable method | Limits to disclose |
| --- | --- | --- |
| Age or deadline logic | Unit tests with controllable clocks | Does not prove all enforcement points use that logic |
| Resource permissions | API and integration tests with real data in test env | Testing one endpoint does not infer whole flow |
| Jobs and state | Controlling event order, retries, mid-step faults | Outcomes depend on accurate data models and versions |
| Concurrent quotas | Synchronized cases plus consistency-mechanism review | One random run showing no bugs is insufficient |
| Crypto, store/key permissions | Matching config, design, and integration checks | Mocks do not verify real service policies |
| Audit and durability | Controlled fault injection, data and pipeline observation | Not just looking at one clean happy-path event |
| Recovery | Realistic scenario drills and reopening checks | Not inferred from backup-success notifications |

You need not repeat every check at every layer. Pick layers capable of distinguishing pass from fail, adding other layers whenever a commitment remains unproven.

### 12.2. Record of a Verification Run

```yaml
criterionId: AC-REV-01
requirementId: SR-REV-01
requirementVersion: "2"
buildReference: "build-example-42"
configurationReference: "config-example-9"
environment: "isolated-test"
scope:
  - "report-gateway"
  - "confirmed-content-paths"
testCaseReference: "TC-REV-03"
method: "integration-and-design-review"
result: "PARTIAL"
evidenceReference: "evidence-example-117"
limitations:
  - "One in-scope enforcement point has not been verified yet"
```

This is a learning record template, not results run on a real system. Real records add timestamps, verifiers, and relevant data or measurement marks. Never place secrets into evidence fields solely for reproducibility.

When results are partial, never flip to pass just because the executed subset passed. Unrun in-scope parts remain insufficiently evidenced.

### 12.3. Abbreviated Traceability Matrix

| Requirement | Sample criteria | Enforcement points | Required evidence |
| --- | --- | --- | --- |
| SR-AUTH-01 | AC-AUTH-01–04 | Ingress API and verification source | Right identity, level, age, and error branches |
| SR-AZ-01 | AC-AZ-01–05 | API, queries, lists, download gateway | Records, fields, relationships, and side effects |
| SR-REV-01 | AC-JOB-01–03, AC-REV-01–02 | Worker, caches, and content-delivery points | State changes, effective marks, and download-path scope |
| SR-DATA-01 | AC-DATA-01–03 | Serialization, temp files, stores, and crypto layer | Content, sizes, permissions, and error handling |
| SR-QUOTA-01 | AC-QUOTA-01–03 | API, state stores, and queues | Final slot, concurrency, retries, and org isolation |
| SR-AUD-01 | AC-AUD-01–04 | Event emitters, outbox, receiver, and stores | Semantics, durability, duplicates, forbidden data, and gaps |
| SR-REC-01 | AC-REC-01–04 | Backups, key service, configs, and reopening | Durations, data points, permissions, and limits |

AC-TIME-01 links additionally to product grant requirements and must not substitute for all of SR-AUTH-01 or SR-REV-01. Record extra relationships explicitly instead of forcing one criterion to have only one source.

### 12.4. Conclusions by Scope and Version

Retain statuses: not evaluated, blocked, failed, partially met, and met within scope. Exceptions or risk acceptances are separate decision attributes, never replacements for satisfaction evidence.

When editing requirements, adding download paths, or changing audit schemas or permission mechanisms, re-evaluate impacted criteria and evidence. Never keep old version outcomes for altered parts merely because criterion names match.

Passing criterion counts do not equal risk-reduction percentages. One failing cross-organization criterion can block release even when many other criteria finished.

## 13. Self-Evaluation and Fixing Weak Criteria

### 13.1. Illustrative Rubric

| Group | Max points | Signs of a strong submission |
| --- | --- | --- |
| Sources and scope | 15 | Includes decisions, assumptions, principals, resources, enforcement points |
| Expected outcomes | 25 | Observable, accurate at equality, states, and side effects |
| Coverage | 25 | Valid, unauthorized, failure, concurrency, and lifecycle paths |
| Methods, data | 20 | Fixtures distinguish behaviors; picks right verification layers |
| Traceability and verdicts | 15 | Accurate versions, evidence, gaps, and ownership |

Total points do not override mandatory conditions. Broad unmeasurable criteria, or tests checking only the UI while the API still serves data, require fixing prior to handover.

### 13.2. Examples of Fixing Vague Statements

| Weak statement | Problem | How to fix |
| --- | --- | --- |
| Nobody can hack the system | Lacks scope or verifiable outcome | Pick scenarios, assets, and behaviors to prevent |
| Only valid users can download | Identity validity is insufficient permission | State initiator, org, scope, and state relations |
| Lock permissions immediately | Lacks source, anchors, and all enforcement paths | Define T0, limits, new requests, and enforcement points |
| Complete logs | Lacks events, fields, and durability | Catalog, schema, write conditions, and failure behavior |
| Data must be strongly encrypted | Lacks policy, enforcement points, and read rights | Reference approved decisions plus config and behavior criteria |
| Backups must work | Does not prove business recovery | Scenario, data, keys, permissions, timestamps, and recovery points |
| All tests pass | May omit untested scope | Evaluate criterion scope and missing evidence |
| More criteria are better | Prone to duplication, conflict, or losing focus | Split by meaningful commitments; maintain end-to-end traceability |

### 13.3. Contradictions to Catch

Never demand both "zero changes whatsoever on rejection" and mandatory audit logging without explaining the exception. Never specify exact-boundary grant expiration yet add cache delays. Never require "completed" events before effects that can still fail.

Never pick measurement resolution coarser than the distinction required and still claim boundary testing. If tools fall short, switch methods or disclose limits; never loosen thresholds to hide instability.

When flaky cases appear, preserve evidence and find root causes. Re-running until one green run appears and discarding red results can hide the exact concurrency or state bugs you need to catch.

## 14. Practice Steps and Handover Conditions

### 14.1. Steps to Execute Yourself

1. Summarize scope and scenario decisions.
2. Select harmful scenarios and link to requirements.
3. Write valid-path criteria first to clarify allowed functionality.
4. Add unauthorized paths using real existing resources.
5. Build boundary tables for MFA age, grants, revocation, sizes, and quotas.
6. Add state changes, background jobs, retries, and concurrency.
7. Describe prohibited side effects alongside allowed audit or protective effects.
8. Select methods for cryptography, storage, audit, and recovery.
9. Prepare test data, time sources, and control mechanisms.
10. Build matrices, evidence templates, and rules for concluding insufficient proof.
11. Review open decisions, assign owners, and state completion prerequisites.
12. Simulate an architectural change and note criteria, cases, and evidence requiring updates.

The exercise does not require operating on customer data or testing a live system. If doing optional hands-on implementation, use permitted environments, identities, and data.

### 14.2. Handover Checkpoints

- Decision sources, scope, and versions exist per criteria group.
- Principals, resources, organizations, and permissions are not collapsed into one "valid" label.
- Expected outcomes are observable, never using live behavior as sole standard.
- Boundaries have clear units, resolution, equality rules, and time sources.
- Revocation, natural expiration, sessions, and auth freshness are distinguished.
- API, worker, caches, stores, and download gateway are covered where relevant.
- Denials create no data or out-of-contract effects.
- Audit reflects actual decisions, commits, or effect observations.
- Quotas include concurrency, failure, and state-release cases.
- Recovery covers data, keys, permissions, and business measurement points.
- Methods and fixtures can distinguish pass from fail.
- Evidence, limits, unknowns, and owners are clearly documented.
- Passing conclusions are not confused with closed tickets or accepted risks.

Security acceptance criteria are useful when they help a team reach the same verdict from defined conditions, behaviors, and evidence. A complete submission shows what must be protected, where, when, and how to prove it, while keeping clear which areas still lack sufficient basis for acceptance.
