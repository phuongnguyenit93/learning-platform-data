# Checklist for Reviewing a Java Module

A Java module may have no obvious authorization bug yet still create privacy risk: returning extra fields in JSON, logging personal data, emitting events containing an entire profile, or keeping analytics data indefinitely. Therefore, a privacy review must trace from purposes and data flows down to source code, configurations, operations, and individual experience.

In this lesson, "module" means a business component or group of functions in a Java application, such as profile management, learning progress, notifications, or reporting. The checklist does not depend on whether the application uses the Java Platform Module System or a specific framework. Examples resemble typical service applications; when using Spring, Jakarta, JPA, or other libraries, adapt to actual versions and architecture.

The review goal is to verify whether the module processes personal data for the intended purpose, collects only enough, provides transparency, limits sharing, supports individual rights, and enforces retention limits. This is one way of applying Privacy by Design to engineering work; the review does not replace assessing legal obligations in specific contexts.

## 1. How to Use the Checklist

Each item is marked with one of four statuses:

| Status | Usage |
| --- | --- |
| Pass | Appropriate evidence exists for the scope under review |
| Fail | Shortcomings found or tests failed to meet requirements |
| Unverified | Insufficient information or required behavior not yet tested |
| Not applicable | Specific justification for this scope, not merely left blank |

Do not treat "no defects seen" as "Pass." A code comment or doc stating data is deleted is insufficient if the deletion job is not active in the deployed environment. Similarly, marking "Not applicable" for sharing is only valid after verifying the module does not send data via other APIs, events, logs, or vendors.

For each Fail item, record: harm scenario, affected scope, accountable owner, remediation, required evidence, and target date. Issues severely affecting processing conditions, access permissions, or individuals' ability to exercise rights must be resolved or escalated for decision before opening the corresponding processing.

## 2. Lock Down Scope and Purpose Before Reading Code

A review should start with a few sentences describing what the module does and why it needs personal data. For example:

> The learning progress module stores completion state so learners can resume courses and view their own progress. Manager reporting is a separate usage flow with its own defined data scope and access permissions.

This description is better than "user data management module," because it lets you ask which fields are truly necessary and which usage flows fall outside the original purpose.

| Item to check | Usable evidence |
| --- | --- |
| Purposes of each processing activity are clear and not merely "to improve service" | Feature descriptions, product decisions, purpose list |
| Applicable processing conditions and requirements have been identified by appropriate owners | Decision records and requirements translated into engineering criteria |
| Individuals whose data is processed are listed, including those who do not log in directly | Subject map and data sources |
| Direct, generated, and inferred data are identified | Field catalog, calculations, and analytics outputs |
| Power dynamics, vulnerable groups, and realistic opt-out options have been considered | Usage-scenario assessment, choice design |
| Assessed whether the change requires a deeper privacy impact assessment | Screening result, decision-maker, rationale, and follow-up actions |

Do not infer processing conditions merely from a database column named `consent`. A technical flag does not explain the purpose, choice content, who made the choice, or whether that choice is applied properly.

## 3. Map Data Across the Module

Do not read only the primary entity. Follow a record from entry point to end of lifecycle, including secondary copies.

```text
Forms / APIs / ingestion sources
            |
            v
   Controller -> Service -> Repository -> Database
                    |
                    +--> Events -> Queues -> Consumers
                    +--> Logs / traces / error monitoring
                    +--> Caches / search indexes
                    +--> Reports / exports / partners
                    +--> Analytics warehouse / backups
```

The diagram is an inspection frame only; a concrete system may have more or fewer branches. Each branch must state what data passes through, for what purpose, who accesses it, and when it is removed.

| Item to check | Usable evidence |
| --- | --- |
| Ingestion sources via APIs, scheduled jobs, admin tools, files, and syncs are listed | Entry-point inventory and job configs |
| Each personal field has a corresponding purpose and storage location | Field – purpose – store matrix |
| Inferred data, computed attributes, and statistical outputs are in scope | Transformation code and output schemas |
| Caches, indexes, file stores, queues, and logs are counted as places that may hold data | Deployment diagrams, configs, and controlled data samples |
| There is a way to locate related records when rectifying or deleting an individual's data | Identifier map and cross-system relationships |
| Every store has an accountable owner and a retention limit or termination condition | Data asset catalog and retention rules |

Internal identifiers, IP addresses, or device IDs can relate to an individual when enabling linkage or identification in context. Do not exclude them from the catalog merely because they lack names or emails.

## 4. Review DTOs, APIs, and Data Contracts

### 4.1. Collect Only What Is Needed

Inspect both forms and APIs. A UI may hide a field while the API still accepts and stores it. A service may also automatically append location, device info, or inferred data the user never entered directly.

| Item to check | Usable evidence |
| --- | --- |
| Request DTOs accept only fields needed for that operation and purpose | DTOs, API docs, and comparison against purpose |
| Unnecessary fields have been removed or reduced in granularity | Schema comparison before and after changes |
| System-managed data such as owner or tenant scope cannot be overwritten from requests | Mapping code and tests sending out-of-privilege parameters |
| Out-of-contract values are handled explicitly, not silently written to extended storage | Behavior with unknown JSON properties, arbitrary maps, and metadata fields |
| Service-required fields are distinguished from fields for optional purposes | Form design and server-side handling |
| Query strings, paths, and filenames do not contain unnecessary personal data | URL patterns, access-log configs, and download flows |

Validation checks input format and bounds; it does not prove a field is necessary or that the sender has permission to change it. A valid email can still be data unnecessary to collect for the operation at hand.

### 4.2. Return Data According to Usage Purpose

Returning entities directly from controllers easily turns storage structure into a public contract. When a new column is added or a relation loaded, that field may leak into JSON unexpectedly depending on serialization settings.

The following example illustrates building an explicit output for a screen needing only completed lesson counts:

```java
public final class ProgressView {
    private final int completedLessons;
    private final int totalLessons;

    public ProgressView(int completedLessons, int totalLessons) {
        this.completedLessons = completedLessons;
        this.totalLessons = totalLessons;
    }

    public int getCompletedLessons() {
        return completedLessons;
    }

    public int getTotalLessons() {
        return totalLessons;
    }
}
```

This DTO does not need email, phone number, or per-session access history. Authorization checks must still happen before fetching and returning data; a small DTO only narrows the output surface.

| Item to check | Usable evidence |
| --- | --- |
| Response DTOs are designed per recipient group and purpose | DTOs, projections, and mapping code |
| No auxiliary endpoint or export path unintentionally returns full entities | Controllers, resolvers, serializers, and export functions |
| ORM relationships do not pull in extra related profiles | Response samples and serialization tests |
| Entity changes do not automatically expand output data | Contract tests against an allowed-field list |
| Extension attributes and error messages contain no out-of-scope data | Error responses, debug fields, and metadata |
| API documentation matches actually returned data, including pagination and filtering | Contract cross-checked against runtime results |

Field-exclusion annotations during serialization can help, but should not be the sole control point. Also inspect exports, events, `toString()`, mapping libraries, and other code paths using the entity.

## 5. Check Object-Level Authorization

Successful login does not grant permission to read every record. In multi-organization or multi-group modules, checks must include data scope and the caller's relationship to the target object.

Illustrative service structure example:

```java
public ProgressView readProgress(Actor actor, UUID learnerId) {
    AccessScope scope = authorization.requireProgressRead(actor, learnerId);

    ProgressRow row = progressRepository
        .findWithinAuthorizedScope(scope, learnerId)
        .orElseThrow(ResourceNotFoundException::new);

    return new ProgressView(row.getCompletedLessons(), row.getTotalLessons());
}
```

`Actor`, `AccessScope`, and related classes are illustrative application components. They must derive identity from an authenticated context; policy and query implementations must actually verify caller, organization, object, and required permission. Naming a method `findWithinAuthorizedScope` alone provides no security guarantee.

| Item to check | Usable evidence |
| --- | --- |
| Authorization checks are enforced server-side for read, update, delete, and export | Policy code and call sites |
| Tenant/organization scope is never taken solely from caller-supplied parameters | Identity and scope resolution sources |
| Repository or query layer constrains to the exact authorized scope | Queries and tests with cross-scope data |
| Permissions are checked per object, not solely via broad roles | Cases for owner, manager, support, and admin |
| Admin endpoints, batch APIs, and background jobs do not bypass required policies | Execution paths outside main controllers |
| Error outputs do not unnecessarily reveal existence or attributes of out-of-scope individuals | Comparing behavior for permitted vs. unpermitted objects |
| Changed or revoked permissions take effect across relevant flows | Session tests, permission caches, and queued tasks |

Cross-access testing is essential: same role in a different organization; same organization for an unassigned object; revoked account; direct API calls bypassing the UI. Do not test only one valid user and one unauthenticated user.

## 6. Review Entities, ORM, and Storage Layer

The data layer directly affects collection minimization, purpose limitation, rectification, and deletion. A storage design convenient for development can cause every feature to read the same overly broad profile.

| Item to check | Usable evidence |
| --- | --- |
| Stored columns and relations all have a current purpose, including legacy unused columns | Entities, migrations, and field catalogs |
| Queries for screens or reports do not fetch unnecessary detailed data by default | Projections, queries, and returned payloads |
| `toString()`, debug methods, or generated code do not send sensitive fields to logs | Entities, DTOs, codegen configs, and log samples |
| ORM caches or application caches have appropriate scope, TTL, and invalidation | Configs and update/delete tests |
| Keys, tokens, and credentials are not managed like ordinary profile fields | Secret storage design, configs, and access control |
| Protections at rest and in transit match risk and access scope | Architecture, key management, and config checks |
| Migrations do not leave unplanned personal data copies behind | Migration scripts, temp tables, export files, and cleanup plans |
| Read replicas, analytics environments, and admin tools fall within retention scope | Copy recipient list and handling procedures |

Encryption is a protective layer; it does not make data less necessary and does not replace authorization. Likewise, replacing names with codes usually only reduces direct identifiability; if re-linkage is possible, assess risk and govern appropriately.

Do not delete columns or relations blindly just because they appear unused. First verify dependencies, retention obligations, and other data paths; then apply controlled changes, including cleaning up old data in related copies.

## 7. Review Logs, Traces, Metrics, and Exception Handling

In Java applications, data commonly enters logs via debug statements, request-logging interceptors, exceptions, or monitoring libraries. Masking data in the UI does not block these paths.

| Item to check | Usable evidence |
| --- | --- |
| Full requests, responses, cookies, or auth headers are not logged by default | Filter/interceptor configs and log samples |
| Error messages do not concatenate raw personal inputs into strings | Exception-throwing and handling code |
| Stack traces and data-layer messages are sanitized before leaving boundaries | Exception handlers, error tracking systems |
| Traces and metrics do not arbitrarily use email, name, or user IDs as labels | Tagging conventions and instrumentation configs |
| Audit logs have clear purpose, fields, read permissions, and retention limits | Audit design and operating policies |
| Data masking is tested against nested formats and malformed inputs | Log tests on both success and failure paths |
| External monitoring tools receive only the approved data scope | SDK configs, data filters, and recipient records |

Risky example:

```java
logger.info("Updating learner: {}", learnerEntity);
```

If the entity's `toString()` prints profile data, a simple update copies the entire record into logs. Operational events can be designed purposefully:

```java
logger.info("progress_update completed; requestId={}", requestId);
```

This example illustrates removing personal payloads from log messages. `requestId` may still allow linking activities and must be governed in context. Cases needing an audit trail of who acted on which object should use a controlled audit design rather than logging arbitrarily into every application log.

## 8. Check Events, Queues, and Background Jobs

A module may protect its APIs well yet emit an overly broad event to many consumers. Background jobs may also run after an individual's purpose, permission, or choice has changed.

| Item to check | Usable evidence |
| --- | --- |
| Event payloads contain only info consumers need for defined purposes | Event schemas and consumer lists |
| Full entities are not emitted merely for recipient convenience | Publisher code and sample payloads |
| Topics, queues, consumers, and admin tools have appropriate access permissions | Permission configs and service accounts |
| Retries, dead-letter queues, and error payloads have retention limits and handlers | Queue configs, cleanup jobs, and runbooks |
| Jobs define clear service identity, data scope, and execution permissions | Job code, service account policies |
| Delayed jobs re-evaluate required conditions at execution or delivery time | Tests when permissions or choices change between enqueue and run |
| Temp exports, result caches, and download links are controlled | File locations, download permissions, TTLs, and cleanup |
| Data deletion or rectification coordinates with relevant consumers | Change-notification flows and cross-system tests |

Do not assume emitting a "user deleted" event means all copies are deleted. Know which consumers must act, how retries work, how failures are detected, and what proves completion. Whether using synchronous calls, events, or a transactional pattern like outbox, evaluate consistency and failure modes of the actual design.

An expired download link does not retract an already-downloaded file. If the business need only requires viewing summary results, review that output design before adding detailed file downloads.

## 9. Check Notices, Choices, and Exercising Rights

Privacy is behavior individuals experience, not just a database property. Reviews must connect UI, APIs, and backend systems.

| Item to check | Usable evidence |
| --- | --- |
| Notices accurately describe data, purposes, recipients, and contacts in relevant scope | Cross-checking content against real processing flows |
| Notices appear at meaningful moments before or during collection per applicable rules | UI flows and API call points |
| Where choices exist, they are distinct, understandable, and enforced in systems | Choice state and full end-to-end flow testing |
| Changing or withdrawing choices propagates to relevant processors when needed | Testing events, caches, and queued jobs |
| Intake exists for access, rectification, deletion, and related requests per applicable scope | Processes, APIs, or support tools |
| Requester verification is proportionate to risk without collecting unnecessary data | Support scenarios and verification data |
| A mechanism exists to locate an individual's data across relevant systems | Identifier map and test results with synthetic data |
| Data returned to requesters is reviewed to avoid exposing others' info | Output samples and filtering mechanisms |
| Requests have statuses, owners, error handling, and clear responses | Case records and overdue alerts per applicable rules |

Do not assume every deletion request has the exact same outcome. Separate what can be deleted, what must be kept under appropriate obligations, and how retained portions are restricted. Decisions and notices must reflect specific context; a `deleted = true` flag does not prove the entire request is complete.

## 10. Check Data Retention and Deletion

Retention limits only work with enforcement and exception handling. For Java modules, inspect job code, schedules, timezones, date calculations, and failure monitoring.

| Item to check | Usable evidence |
| --- | --- |
| Each data category has a retention limit or termination condition tied to purpose | Retention matrix and approvers |
| Retention clock trigger matches: creation, end of service, or other event | Expiration logic code and source date fields |
| Expiration jobs are actually enabled in deployed environments | Runtime configs and job run results |
| Boundary dates, records missing timestamps, and job failures are tested | Test data and test outcomes |
| Deletion is idempotent, supports retries, and detects failures | Behavior on mid-run failure and re-execution |
| Related caches, indexes, summary tables, files, and recipients are handled | Data cleanup map and verification results |
| Data kept under exceptions is separated or appropriately restricted in use | Decision basis, scope, permissions, and review date |
| Backups have retention limits, access controls, and proper restore procedures | Backup policies and restore drills |
| Post-restore, required rectification/deletion decisions are reapplied before serving | Drill results and pre-opening verification steps |
| Data tracking deletion itself is minimized and retention-bound | Orchestration record or execution trail design |

Backups typically behave differently from live systems. Do not claim "deleted everywhere immediately" if backups persist on their own lifecycle. Accurately describe how data is restricted, when it expires, and what happens upon restore.

Soft deletion can serve an operational window while still retaining data. If records remain readable, searchable, or restorable, assess retention and access permissions for that data. Conversely, aggregated data cannot automatically be kept indefinitely if it still allows identifying or inferring individuals.

## 11. Check Development, Testing, and Deployment Configurations

| Item to check | Usable evidence |
| --- | --- |
| Tests use appropriate synthetic data by default instead of copying production | Fixtures, data generators, and provisioning processes |
| Test files, snapshots, and sample resources contain no unexpected real personal data | Resource reviews and test-data governance rules |
| Pipelines do not print payloads, sensitive vars, or production records into build logs | CI configs and sample outputs |
| Debug settings, body logging, and admin UIs are controlled in production | Effective configurations and deployment checks |
| Secrets are managed properly, never in code, tests, or shared files | Config loading mechanisms and access controls |
| Libraries, SDKs, and trackers are reviewed for data collected or sent | Dependency lists, configs, and network flows |
| Vendors and external services have clear purposes, scope, retention, and responsibilities | Assessment records, agreements, and config checks |
| Operational docs include incident steps, access revocation, and copy cleanup | Runbooks and relevant drill results |

If near-realistic data is needed to reproduce a bug, define minimal scope and suitable safeguards for that situation. Replacing names and emails does not guarantee preventing identification if behavioral history or rare attributes remain. Evaluate data generation or transformation methods against re-linkage risk rather than calling any masked data "anonymous."

## 12. Minimum Verification Test Suite

Depending on risk, teams can add integration tests, contract tests, manual reviews, or operational drills. These scenarios catch gaps that isolated unit tests often miss:

| Scenario | Outcome to verify |
| --- | --- |
| User swaps `learnerId` or organization scope in request | Cannot read or modify out-of-privilege data; response leaks no extra info |
| A new profile field is added to an entity | Existing responses do not automatically expose the new field |
| Failing request contains personal data nested across JSON levels | Logs and error trackers do not receive out-of-design payloads |
| User turns off a choice before a queued job runs | Job follows processing rules for the changed condition |
| Manager's permissions are revoked before downloading a report | Permissions are evaluated per design at the appropriate access time |
| Deletion fails in search index but succeeds in primary database | Failure is detected, retried, and not falsely reported complete |
| Record passes expiration boundary and job re-runs | Record is handled properly; re-running causes no unexpected side effects |
| Restoring a backup containing data subject to a deletion request | Required decisions are reapplied before opening data for use |
| Exporting reports with small groups and overlapping filters | Cannot easily infer unauthorized individuals; additional safeguards apply if needed |
| Collecting audit evidence for the tests themselves | Evidence suffices for evaluation without creating an unnecessary personal data store |

You do not need to turn every checklist line into a unit test mirroring implementation statements. Prioritize tests capable of catching discrepancies between policy and actual behavior, especially at API boundaries, authorization, queues, and secondary systems.

## 13. Template for Recording a Finding

A good finding connects a technical issue to human harm and remediation actions.

| Field | Example |
| --- | --- |
| ID | JAVA-PRIV-08 |
| Scope | Partner learning-progress export feature |
| Evidence | Export file includes emails and per-session access logs even though purpose only needs aggregate progress |
| Harm scenario | Learners are identified and tracked in detail outside defined purposes |
| Root cause | Reusing the same entity and exporter for internal admin and partner reports |
| Mitigation | Create separate output, drop unnecessary fields, enforce small-group and export controls |
| Owner | Feature owner coordinating with data and engineering teams |
| Acceptance | Verify outputs, export API, scheduled delivery jobs, and unauthorized-call cases |
| Residual | Recipients can still store received info; must govern purpose, retention, and recipient duties |
| Decision | Authorized decision-maker decides post-verification; record conditions and review date |

Avoid writing "missing DTO, high severity" and stopping there. A missing DTO is a design symptom; the risk lies in what data can go to whom and what harm may result. Also do not downgrade risk just because the code fix is few lines: scope of harm is not proportional to patch size.

## 14. Pre-Release Review Completion Criteria

A module does not need a vague promise of "zero remaining risk." It needs an evidence-based decision for the deployment scope.

Before concluding, reviewers should confirm:

- Purposes, data, recipients, and retention limits for the release scope are clear.
- Related collection, usage, sharing, logging, and background job paths have been reviewed.
- Deficiencies preventing processing conditions or creating unacceptable risk have been resolved or forced release scope narrowing.
- Key controls have effectiveness evidence, not just tickets marked Done.
- Residual risks, unverified portions, and evaluation limits are clearly documented for the authorized decision-maker.
- Operators know how to monitor failures, handle individual requests, and re-evaluate when the module changes.

If adding new fields, purposes, partners, report types, or inferences, reopen the relevant checklist sections. A review applies to a specific version and scope; it does not automatically cover subsequent changes.

## 15. Practical Exercise

Pick a familiar Java module and perform a scoped review on one flow, such as reading profiles or exporting reports:

1. Describe the purpose and map the data flow, including logs and secondary copies.
2. Pick the five highest-risk checklist items in that flow.
3. For each item, record evidence and status; do not mark "Pass" merely from reading a method name.
4. Write one finding using a harm scenario and propose a data-reducing or scope-narrowing change.
5. Design one unauthorized-access test and one cross-system rectification/deletion test if relevant.
6. Record untested areas, owners, and conditions to complete the review.

The exercise deliverable is a record detailed enough for someone else to re-verify the decision. When purposes, source code, configurations, and evidence are linked, the checklist becomes an everyday engineering tool for protecting privacy.
