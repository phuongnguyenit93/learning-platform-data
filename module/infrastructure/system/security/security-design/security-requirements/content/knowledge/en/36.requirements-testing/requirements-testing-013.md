# Privacy testing: verifying privacy protection requirements

## 1. What must privacy testing answer?

Privacy testing is testing aimed at evaluating whether a system processes personal data in accordance with defined privacy requirements.

A system may authenticate and authorize properly yet still collect excessive information, send support content to unnecessary analytics tools, or retain data longer than finalized policy permits. Therefore, privacy testing must go beyond the question "can strangers read the data?".

Key questions include:

- Which data does the system collect, and for what purposes?
- Is unnecessary data being collected or inferred?
- Which identities, components, or recipients are permitted to process each field?
- Are user choices enforced across relevant processing paths?
- Where is data stored, for how long, and how is it deleted?
- Do caches, indexes, logs, background jobs, exports, and backups make data reappear?
- Do responses and evidence support the exact scope concluded, or promise more than was verified?

Inputs for privacy testing are product requirements, data flows, data classification, applicable policies, and verification criteria. Applicable obligations must be determined by responsible owners; the test suite must not infer mandatory obligations or deadlines merely from a feature name.

This lesson uses hypothetical milestones and policies to illustrate how to verify. They are not default thresholds applicable to every organization.

## 2. Distinguishing privacy from data security

Data security and privacy overlap significantly yet are not identical.

| Perspective | Example verification question |
| --- | --- |
| Data confidentiality | Can unauthorized people read support ticket contents? |
| Integrity | Can privacy data and choices be modified without authorization? |
| Availability and recovery | Can required data be restored per requirements? |
| Processing purpose | Is contact data used for activities outside permitted purposes? |
| Minimization | Does the statistics dashboard actually need emails and ticket contents? |
| Lifecycle | Does expired data still exist in indexes, exports, or background flows? |
| Transparency and choice enforcement | UI says analytics is disabled, yet does the system still emit events? |

An analytics account granted technical permissions can still receive fields unnecessary for its purpose. That is a privacy gap even when login mechanisms work properly.

Conversely, documentation describing proper purposes does not prove APIs, SDKs, and background jobs actually obey that description.

### 2.1. Identifying personal-related data

Consider both direct data and linkable data:

- Names, emails, phone numbers, and addresses.
- Account, device, or session identifiers.
- Free-form content in support tickets.
- Metadata such as timestamps, action histories, and correlation info.
- Inferences or segmentations attachable to a person.
- Surrogate IDs still joinable back to identities.

Hashing, encrypting, masking characters, or replacing names with codes does not automatically make data anonymous. If linkability or re-identification remains possible within usage context, evaluate and protect accordingly.

Do not mark a field "non-sensitive" merely because a real name is not immediately visible in the value.

## 3. Starting with a data map and measurable requirements

### 3.1. Following data across the full flow

A minimal diagram should describe:

**Collection source → API → business store → cache/index → background processing → recipients → exports → logs/backups → deletion or expiration.**

A field not stored in the primary database can still enter request logs, dead-letter queues, or browser-side trackers.

For each critical flow, record:

| Attribute | Question to answer |
| --- | --- |
| Data category | Which fields, identifiers, or contents are processed? |
| Subject and scope | Who, which account, or which tenant does the data relate to? |
| Purpose | Which feature needs this data? |
| Source and recipients | Who generates it, which components receive it, any external parties? |
| Permissions and choices | Who may use it; which user choices govern processing? |
| Storage and copies | Which caches, indexes, queues, files, logs, or backups exist? |
| Lifecycle | When storage begins, when it expires, any exceptions? |
| Deletion and recovery | Through which mechanism is it deleted; when restoring old data what must be done? |
| Verification | Where to observe, how, and with what limitations? |

This inventory must reflect the real architecture. Do not treat ignorance of a copy's existence as proof that the copy does not exist.

### 3.2. Turning objectives into requirements

Objective:

> Respect privacy and use data only when necessary.

More testable requirement:

> Optional analytics events contain only fields on the approved list; they contain no emails, phone numbers, or support ticket contents. Event emission occurs only when the choice for this purpose is enabled.

Requirements should state clearly:

- Purpose and in-scope fields.
- Authoritative decision source.
- Conditions for enabling, disabling, or changing.
- Mandatory enforcement points.
- Timing thresholds if delayed processing exists.
- Failure behavior and conclusion criteria.

Do not use a phrase like "data is hidden" without specifying whether hidden in the UI, API responses, stored data, or all related copies.

## 4. Running example: multi-tenant customer support portal

### 4.1. Product context

A support portal has features:

1. Users create contact profiles and submit support tickets.
2. Staff process tickets within granted scope.
3. Managers view statistics dashboards.
4. The product has optional behavioral analytics.
5. Users can request data export or deletion within published policy scope.
6. The system has caches, search indexes, workers, logs, and backups.

The example policy selects behavioral analytics as default-off, enabled only when users opt in for that purpose. This is the illustrative product's choice; do not infer every data-processing activity must use the same mechanism.

Ticket handling necessary for the service and optional analytics are separated in requirements. Disabling analytics must not cause users to lose the ability to submit tickets.

### 4.2. Illustrative data catalog

| Group | Data | Purpose and limits |
| --- | --- | --- |
| Contact profile | Name, email, phone if provided by user | Support contact; do not route automatically into optional analytics |
| Support ticket | Content, attachments, status, participants | Resolving tickets within granted scope; may hold multi-person data |
| Statistics | Ticket counts, issue categories, handling times | Dashboard does not need email lists or full ticket content |
| Optional analytics | Event code, timestamp, analytics ID if needed | Per choice for defined purpose; has allowed field list |
| Audit and logs | Action, outcome, needed object, correlation ID | Traceability and operations; secrets and excess content prohibited per rules |
| Exports | Dataset prepared for a request | Check owner, related persons, lifetime, and download rights |
| Backups | Recovery copies potentially holding old data | Restricted access, separate lifetime, includes deletion-application step before reopening |

Ticket contents and attachments must be included in scope. Deleting only the email column in the profile table does not prove no related data remains in free text.

### 4.3. Source requirements

| ID | Illustrative requirement | Verification direction |
| --- | --- | --- |
| PRV-COL-01 | Forms and APIs collect only defined profile fields; do not collect extra info outside the catalog | Send synthetic data and check requests, stores, and forwarding flows |
| PRV-PUR-01 | Contact data and ticket content must not be sent into optional analytics flows | Inspect event schemas, queues, and simulated recipients |
| PRV-CHO-01 | Optional analytics is default-off; switching to off must stop new events within at most 60 seconds from when choice is committed | Test before choosing, after enabling, after disabling, and pending jobs |
| PRV-ACC-01 | Staff access only tickets and fields within granted scope; dashboards return only defined statistical data | Test roles, tenants, API fields, and export paths |
| PRV-LOG-01 | In-scope log sources contain no tokens, full phone numbers, or prohibited ticket content | Trigger events and errors with synthetic markers, inspect sources |
| PRV-EXP-01 | Exports may be downloaded only by valid requesters within right data scope; handle others' data per approved rules | Check identity, tenant, contents, and download deadlines |
| PRV-DEL-01 | Within 24 hours from when a deletion request is verified and accepted, online-deletion-scoped data must be processed at listed stores | Inspect each store, replica, and related job |
| PRV-REC-01 | Backups expire on a cycle of at most 30 days from creation; restored data must not reopen for business before applying relevant deletion requests | Check expiration policies and recovery drills with reconciliation gates |

The thresholds 60 seconds, 24 hours, and 30 days are hypothetical for the example. Real requirements need appropriate grounding and explicit measurement methods.

PRV-DEL-01's scope does not automatically include immediately deleting every backup. If data must be retained per confirmed policy or obligations, describe exact data types, purposes, access permissions, lifetimes, and exceptions.

Do not report "all data was completely deleted" when only online deletion finished while backups or retained groups still exist.

## 5. Creating test data and observation methods

### 5.1. Using traceable synthetic data

Create two tenants, multiple users, and unique markers per run:

| Object | Test data |
| --- | --- |
| USER-A | Belongs to tenant A, profile has distinct contact markers |
| USER-A2 | Same tenant A, has data in a shared ticket |
| USER-B | Belongs to tenant B, has no permission on tenant A tickets |
| AGENT-A | Staff granted a subset of tenant A tickets |
| MANAGER-A | Views dashboard per statistical field set |
| Analytics sink | Simulated recipient for optional analytics flow |

Test addresses like `privacy-user-a@example.invalid` and markers like `SYNTHETIC-PRIVACY-<run-id>` can be used. Never send notifications to real people or use customer data as fixtures.

Attach markers to inspected places, such as profile fields, ticket contents, and test files. Each group should have distinct markers to identify which data category took the wrong path.

Do not search solely for a generic name string likely to collide with other data.

### 5.2. Do not treat marker search as the only method

Data can be encoded, compressed, hashed, or transformed into another identifier. Not finding raw strings does not prove no personal data passed through.

Combine:

- Inspecting schemas and actual field lists.
- Tracking identifier mappings and permitted link relationships.
- Inspecting data after known transformations.
- Observing requests, events, recipients, and stored data.
- Confirming sufficient observation sources and time windows for tests.

If an event holds only an analytics ID, you still need to know whether that ID can be joined back to an account. Do not label every random ID "anonymous."

### 5.3. The test suite itself must protect data

Keep synthetic fixtures and least-privilege observation rights. Reports should not copy tokens, real private content, or credentials so others can reproduce.

When saving sample requests or export files, use synthetic data and record sources. If redacting evidence, preserve sufficient relationships for reviewers to understand conclusions.

## 6. Testing collection, minimization, and purpose

### 6.1. Collecting exact catalog fields

Test both UI and APIs:

1. Check fields requested by the UI.
2. Send direct requests with out-of-catalog fields.
3. Compare responses and data actually stored.
4. Observe events, logs, and forwarding flows.
5. Confirm no field is added automatically without requirement permission.

If policy is rejecting out-of-catalog fields, tests must check rejection. If policy is ignoring them, prove those fields are neither stored nor forwarded. Data-binding mechanisms must not decide this implicitly.

### 6.2. Dashboards return no excess data

Use MANAGER-A to view the dashboard. Check:

- API returns only approved statistical fields.
- Does not return emails or ticket contents and merely hide them in the UI.
- Downloaded files, tooltips, HTML data, and client-side state contain no forbidden fields.
- Pagination, filter parameters, or alternate export paths do not expose data beyond purpose.
- Tenant B data does not appear.

If the dashboard has very small groups, examine requirements on identity inference risks. Returning only counts or stripping names does not automatically prove data is anonymous. If small-group suppression exists, verify both thresholds and multi-query inference paths within defined risk scope.

### 6.3. Testing purpose boundaries

Create a ticket with a dedicated marker in its content, then perform normal actions. Observe the analytics sink and related queues.

Per PRV-PUR-01, ticket contents, emails, and phone numbers must not appear in optional analytics flows, even when the user enabled that feature.

Opting into analytics does not automatically widen the allowed field list. Verify both the sending condition and the sent content.

## 7. Testing user choices and background processing

### 7.1. Before enabling and after enabling

For new users, test default-off across relevant points:

- Displayed UI state.
- Authoritative server-side value.
- Client-side storage and analytics components.
- Events generated, queued, and sent to recipients.

Perform actions capable of generating analytics. No optional events may occur simply because an SDK auto-initializes before the user chooses.

After enabling, trigger a valid event to confirm the observation flow actually works. If the sink receives no events even when permitted, seeing zero events while off does not prove choice enforcement works.

In both cases, essential support features must operate per requirements. Do not assert "zero logs or requests whatsoever," as the system may still need to record security events or perform other defined features.

### 7.2. Disabling while events are pending

To concretize PRV-CHO-01, the example chooses the rule: after the 60-second deadline, the system must not generate or send optional analytics events not yet delivered to recipients, including events pending in queues.

Rules for handling data already ingested by recipients beforehand belong to separate lifecycle requirements. Do not assume disabling a feature means all historical data is instantly erased.

Scenario:

1. Enable analytics and confirm one event sends properly.
2. Hold another event at a wait point before the worker sends.
3. Disable analytics and take `t0` as when the change committed at the decision source.
4. Wait past the threshold with controlled error-margin measurement.
5. Trigger a new event and let the worker process the pending event.
6. Confirm neither is sent under the chosen rule.
7. Confirm support features still work.

Use test-suite synchronization points to hold the worker, rather than relying on "waiting a bit" and hoping the event stays in the queue.

If the choice source is unavailable, this example chooses not sending optional analytics until permitted state is determined. Have a test for that behavior. Do not generalize it into a default failure policy for all features.

### 7.3. Multiple sessions and multiple enforcement points

If choices tie to an account, test changing in one session then triggering events in another session or background job.

If the product has pre-login and post-login states, rules are needed on linking or migrating choices. Do not automatically turn an unchosen state into enabled when the user logs in.

A browser-side flag is insufficient to prove workers and server-side sending paths apply the same decision.

## 8. Testing access, masking, and exports

### 8.1. Least-privilege access by needed data

Build a matrix of identities, tenants, tickets, and fields:

- USER-A reads data within own scope.
- USER-B receives no tenant A data even if knowing IDs.
- AGENT-A reads only assigned tickets and fields needed for work.
- MANAGER-A receives statistical data per contract.
- A technical identity does not receive full records merely for being on the internal network.

Test APIs, file downloads, search, previews, and alternate access paths if any. Do not confirm merely that the UI hides a field.

Access permissions support purpose limitation. Technical tests cannot by themselves prove every human intent for data use; conclusions must stay grounded in observable behaviors, permissions, and enforcement points.

### 8.2. Masking must fit scope

If a role may see only masked phone numbers:

- Check displayed values.
- Check API bodies, HTML data, and client-side state.
- Check export files and errors.
- Check copy or data-download features.
- Confirm full values are not sent to the client and merely masked by the UI.

Masking data does not automatically make information anonymous. Remaining parts can still link to users, especially when combined with other fields.

### 8.3. Exports can contain multiple people's data

A shared ticket involves USER-A and USER-A2. When USER-A requests an export, check approved rules for content relating to other people.

Do not assume every field in all related tickets is exported intact. Specify fields retained, stripped, masked, or handled otherwise.

Key assertions:

- Requester is verified and authorized for export scope.
- Others cannot download the export by swapping IDs.
- Tenant B does not appear in the file.
- Contents match multi-subject data rules.
- Temporary files and exports expire per policy.
- Retries do not mix files across requests.
- Caches do not serve private files to other sessions.

In this example, download paths require a valid session, the exact requester, and unexpired validity. If the product chooses standalone bearer download links, separate models and tests are needed for that mechanism.

An anti-caching header is a configuration signal to check, yet insufficient to prove every cache layer obeys properly. For paths involving proxies or caches, use distinct synthetic sessions to test real behavior.

## 9. Testing scoped data deletion

### 9.1. Defining what completion means

A deletion request should state:

- Verified subject, tenant, and identity.
- In-scope data categories and stores.
- Clock-start milestone for deadlines.
- Mechanism handling other people's data in shared records.
- Retained groups and approved bases, if any.
- Lifecycle of exports and copies.
- How old data is prevented from being recreated.
- Backup status and handling steps on recovery.

PRV-DEL-01 uses the milestone when the deletion request is verified and accepted, not when the user merely opened the request page. The test suite must compare against the right milestone.

Do not call an action "complete deletion" when it merely disables login or hides accounts in the UI.

### 9.2. Tracking every storage location

Create data with markers across in-scope sources, then submit a deletion request and check:

| Potential data location | Check |
| --- | --- |
| Primary record store | Fields and records processed per policy, not merely hidden from one API |
| Caches | Do not return old values past deadline |
| Search indexes | Cannot find deleted data or show old previews |
| Files and attachments | Access rights and lifecycle match scope |
| Exports | Prepared or pending exports handled per rules |
| Queues and dead-letter queues | Hold no data surviving past lifecycle or replaying to recreate records |
| In-scope recipients | Appropriate actions or confirmations per processing contract |
| Logs and audit | Comply with separate field catalogs, lifetimes, and exceptions |
| Backups | Track expiration and prevent reappearance on restore |

Searching markers in one store is only part of checking. Know whether jobs ran, what status records hold, and which transformations might erase marker strings while keeping related data.

If a recipient lacks confirmation or sufficient inspection capability, do not mark that part complete yourself.

### 9.3. Testing retries, contention, and late-arriving data

Key scenarios:

- Resubmitting the same deletion request after timeout.
- A worker updating records running when the deletion request is accepted.
- An old message replayed after deletion.
- Synchronization from another store bringing old data back.
- An export created pre-deletion completing afterward.
- USER-A's deletion request accidentally affecting USER-A2 or tenant B.

The system may need suppression state preventing recreation from old flows or a deletion-request ledger. Implementation must fit the architecture.

Information kept to prevent recreation also needs minimization, access control, and lifetimes. Do not automatically treat hashed identifiers in a ledger as anonymous data.

A user actively re-registering validly later is a different business scenario. Tests must distinguish permitted fresh creation from old data returning due to delayed processing.

### 9.4. Retained data must be explicit and bounded

If confirmed policy permits or requires retaining a data group:

- Record the exact group, fields, purpose, and lifetime.
- Restrict access and use outside retention purposes.
- Do not keep entire contents just because a small portion must survive.
- Track when exceptions expire.
- Reflect honestly in request-processing outcomes.

Do not use a label like "audit" or "operational support" to retain all data indefinitely by default.

The test suite verifies execution of finalized rules. Whether rules satisfy applicable obligations must be confirmed through corresponding ownership, not inferred from green test results.

## 10. Testing retention and recovery

### 10.1. Lifetime boundary values

For each policy, clarify:

- Milestone measured from creation, ticket closure, contract end, or which event.
- Calculated by absolute duration or calendar days.
- Cleanup job schedule and maximum permitted latency.
- Behavior when data is updated.
- Retention holds and end conditions.
- Handling when cleanup jobs fail.

Test before, at, and after deadlines using controllable clocks or time data in the test environment. You do not need to wait weeks in a test if the system has reliable time-simulation methods.

If requirements have a hard deadline, do not add "cleanup grace time" in assertions yourself. If latency is allowed, put it into the contract and measurement method.

### 10.2. Deleted data must not automatically return from backups

PRV-REC-01 assumes the system has a sufficiently reliable deletion-request tracking source, preserved independently of the dataset being restored.

Scenario:

1. Create USER-A's profile and synthetic data.
2. Create backup B0 containing markers.
3. Accept deletion request, complete online processing, and confirm related stores.
4. Restore B0 in a controlled recovery environment.
5. Keep business paths, workers, and outbound flows closed.
6. Apply deletion requests from the authoritative tracking source.
7. Check data, caches, and indexes post-reconciliation.
8. Reopen features only when finalized conditions are met.
9. Confirm no restored marker was sent externally before reconciliation.

If restoring both primary data and the ledger to the same old point in time, the system can lose knowledge that the deletion request occurred. In that case, fix the authoritative-source design rather than merely adding a post-restore marker search test.

### 10.3. Backup expiration and conclusion boundaries

Per the example, backups have a maximum lifetime of 30 days from creation. Tests must check managed copies, retention policies, and cleanup outcomes within scope.

A backup disappearing from a displayed list does not automatically prove all copies ended their lifecycle. Verify storage mechanisms and appropriate confirmation methods.

If choosing cryptographic erasure via key destruction, clear requirements are needed on key scope, key copies, and related data. Do not claim data is unrecoverable merely because one key reference was deleted while other keys remain or the key is shared with data that must be retained.

Conclusions must distinguish processed active data, backups awaiting expiration, and policy-retained groups. User-facing status interfaces must state accurately what completed in language users understand.

## 11. Test case templates and pseudocode

### 11.1. Specification for disabling analytics test

```yaml
testId: PRIV-CHOICE-WITHDRAW-01
requirementIds:
  - PRV-CHO-01
  - PRV-PUR-01
subject: "Synthetic user USER-A"
purpose: "Optional behavioral analytics"
preconditions:
  - "Choice is enabled and valid events can be sent"
  - "One event is held before the worker's send point"
action:
  - "Disable choice and record commit timestamp t0"
  - "After t0 plus 60 seconds, trigger a new event and let old job run"
expected:
  - "Neither in-scope event is sent to analytics sink"
  - "No email, phone number, or ticket content sent"
  - "Essential support features continue working"
observations:
  - "Authoritative choice source"
  - "Event producer, queue, and worker"
  - "Simulated recipient and related logs"
```

When executing, control time-measurement error and ensure the job passed the send-decision point. An unrun job is not evidence the choice was enforced.

### 11.2. Pseudocode checking catalog-based deletion

```text
fixture = createSyntheticPrivacyFixture(runId)
assert fixture.isPresentInExpectedStores()
assert observers.areReady()

request = submitVerifiedDeletionRequest(fixture.subject)
scope = loadApprovedDeletionScope(request.policyVersion)

result = waitForDeletionProcessing(request.id)
if result.didNotReachRequiredObservationPoint:
    recordInconclusive("Insufficient observation of deletion outcome")
    stopTest()

for store in scope.onlineStores:
    assert requiredDeletionActionCompleted(store, fixture.subject)
    assert forbiddenDataNotAvailableThroughRelevantPaths(store)
    assert allowedRetainedDataMatchesPolicy(store)

assert delayedMessagesCannotRecreateOldProfile(fixture.subject)
assert noCrossSubjectOrCrossTenantDeletion(fixture)
assert backupStateReportedAccordingToPolicy(request.id)
assert userFacingResultMatchesActualCompletedScope(request.id)

recordEvidenceWithoutRealPersonalData()
```

This is pseudocode, not a library API. The `scope` catalog must come from confirmed requirements and data maps; do not let an incomplete store list produce a false PASS.

For retained data, assertions must check specific fields, purposes, and limits. Do not check only for an `exception = true` flag.

## 12. Evaluating results and evidence

A privacy test result should tie to:

- Requirement ID and test ID.
- Policy version, purpose, and data scope.
- Build, configuration, and environment.
- Synthetic fixtures, tenants, and required identities.
- Observation sources, time window, and error bounds.
- Relevant schemas, events, job statuses, or reconciliation results.
- Expectations, actual outcomes, and per-part assertions.
- Completed groups, pending groups, and managed exceptions.
- Limitations with external parties or unobservable sources.

Distinguish:

| Result | Meaning |
| --- | --- |
| PASS | In-scope assertions were observed and passed |
| FAIL | Evidence contradicts requirements, e.g. still sending ticket contents to analytics |
| ERROR | Test suite or infrastructure did not execute properly |
| INCONCLUSIVE | Activity occurred yet lacks sufficient observation to conclude |
| SKIPPED | Test did not run with a recorded reason |

For example, seeing no data at the recipient because the simulator was turned off lacks basis, not PASS. Not finding profiles via API while data remains in deletion-scoped indexes fails to meet the corresponding requirement.

Reporting "meets all privacy requirements" overreaches a bounded test suite. Conclusions must state versions, flows, purposes, data groups, and verified conditions.

## 13. Integrating into the development lifecycle

Privacy tests should be designed when specifying data flows, not left until the end to grep logs for sensitive info.

Can be layered as:

| Layer | Suitable content |
| --- | --- |
| Logic | Allowed field sets, purpose rules, choices, and lifetimes |
| Integration | APIs, permissions, queues, caches, indexes, and outbound flows |
| Client-side | Forms, storage, SDKs, real requests, and responses |
| End-to-end | Exports, choice changes, and deletion across multiple stores |
| Recovery drills | Reconciling deletion requests before reopening old data |

Review again whenever adding a field, SDK, recipient, report, replica, or processing purpose. A small change in tracking or logging can create a new data flow.

When bugs are discovered, link to source requirements, preserve old results, remediate, and rerun impacted areas. Skipped tests or broken observation tooling must be tracked as evidence gaps.

## 14. Common pitfalls and checklist

| Pitfall | Consequence | Remedy |
| --- | --- | --- |
| Testing only authorization | Misses over-collection, purpose, and lifecycle | Follow data and purpose |
| Masking only in the UI | APIs or client data still hold full info | Check responses and export paths |
| Not finding markers and concluding clean | Misses surrogate IDs and transformations | Combine schemas, mappings, and traces |
| Disabling choice yet changing only UI flags | Workers or SDKs still send | Check authoritative sources and every enforcement point |
| Deleting primary profile yet skipping indexes, queues | Data remains reachable or returns | Use store inventory and test delayed processing |
| Treating hashing or masking as anonymous | Underestimates linkability | Analyze re-identification context |
| Reporting full deletion while backups remain per policy | Misstates scope | Separate completed, pending, and retained parts |
| Restoring backups first then thinking about deletions | Old data may be reused | Put a reconciliation gate before opening business features |
| Keeping all data under an audit label | Retains beyond scope and purpose | Specify each group, field, and lifetime |
| Using real data to spot leaks easily | Increases risk from the test suite itself | Use marker-tagged synthetic fixtures |

Before accepting results:

- [ ] Confirmed source requirements, purposes, and policies exist.
- [ ] Data map includes relevant copies and recipients.
- [ ] Synthetic fixtures exist for multiple subjects and tenants.
- [ ] Both allowed and prohibited data fields are tested.
- [ ] Choices are enforced on clients, servers, and background jobs per scope.
- [ ] APIs, search, exports, and logs omit no access paths.
- [ ] Deletion and retention have start milestones, deadlines, exceptions, and per-store evidence.
- [ ] Replays, contention, and restores do not bring old data back against requirements.
- [ ] Results accurately reflect completed parts and limitations.
- [ ] Missing observations or unrun tests are not counted as PASS.
