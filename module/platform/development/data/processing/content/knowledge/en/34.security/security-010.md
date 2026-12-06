# Controlling Permissions for Reruns, Rule Edits, and Result Publication

> **Chapter: Security — module `DATA_PROCESSING`.** A data processing pipeline can normalize, filter, transform, group, join, and aggregate data with Java Collections/the Stream API, then write outputs for reports or downstream systems. When allowed to **rerun data (replay/backfill)**, **modify processing rules**, or **publish results**, operators can alter business data on a large scale. Therefore, controls must govern who may act, on which data, under which rule version, with what approvals, and how actions are traced and rolled back. This lesson applies to batch, streaming, and distributed processing, connecting to state, time windows, backpressure, errors, and correctness verification.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish three sensitive permissions: **triggering reruns**, **authoring/editing rules**, and **publishing/switching the active serving output version**.
2. Apply **least privilege**, *separation of duties*, and deny-by-default when designing permissions for users, services, and workers.
3. Design bounded approval workflows covering **data scope, rule version, source cut, candidate output, and expiration**.
4. Enforce immutability, reproducibility, and integrity of configs, outputs, checkpoints, change history, and audit logs.
5. Implement backend authorization checks and test privilege escalation, wrong-tenant reruns, request replay, and post-approval tampering.

## 2. Running Scenario: Fixing Revenue Calculation

A pipeline reads order events, normalizes `customerId`, filters `status == PAID`, joins customer data, and aggregates daily revenue. A business bug is found: some `REFUNDED` orders were previously counted as paid. The data team wants to fix the rule, rerun 90 days of history, and switch the new report into production.

**Security and integrity** questions arise even if the Java computation is right:

- Should someone allowed to run daily jobs also be allowed to reprocess 90 days and overwrite the active reporting table?
- Should the person who edits `status == PAID` be allowed to self-approve and publish the output they generated?
- Could an approval issued for Customer/Tenant A be reused to run Tenant B's data?
- Could an approved rule be altered between candidate generation and publication?
- If the job dies mid-run or publishing fails, will readers see half old data and half new data?
- If published results turn out wrong, can we tell who did what, with which inputs and rules, and roll back to the previous version?

Issues can stem from human mistakes, weak configuration, or malicious intent. Access controls must be enforced in **orchestration services, config stores, state stores, and output sinks**, not just on UI buttons.

## 3. Identifying Assets, Actions, and Trust Boundaries

| Asset to Protect | Examples in `DATA_PROCESSING` | Risk Without Controls |
| --- | --- | --- |
| Source data | Events, CDC logs, batch files, snapshots, offsets | Wrong-scope runs, reading out-of-tenant data, data tampering/deletion |
| Processing rules | Normalization, filters, mappings, joins, windows, aggregations, schemas | Silently altering rules to skew reports or leak data |
| State and checkpoints | Per-key totals, windows, dedup IDs, source positions | Replays causing lost/duplicated data, restoring wrong versions |
| Jobs and run configs | Backfill date ranges, batch sizes, concurrency, sinks | Resource exhaustion, overload, writing to wrong targets |
| Result candidates | Staging tables, versioned files/objects, manifests | Swapped between validation and publication |
| Published version pointer | `active_version`, views, or manifest pointers | Readers seeing unverified data or mixed versions |
| Audit logs | Who requested, who approved, which versions and checksums | Inability to attribute accountability or verify events |
| System secrets | Source-read credentials, sink-write credentials, signing keys | Worker escalation to system-wide administrative rights |

An authorization decision should evaluate all five factors:

| Component | Question |
| --- | --- |
| **Subject** | Who is calling? Authenticated identity, human account or service account, roles/scopes? |
| **Action** | Requesting `RERUN`, creating a rule draft, approving a rule, or `PUBLISH`? |
| **Resource** | Which tenant/dataset, staging or production environment, which output target? |
| **Context** | Input cut, rule version, operation digest, expiration, change ticket, candidate state, approval? |
| **Policy** | Which policy allows or denies this operation at decision time? |

The default outcome is **DENY** when data is missing or permissions are insufficient. `ADMIN` should not be an arbitrary shortcut to bypass approvals; emergency procedures require dedicated permissions, short lifetimes, and independent auditing.

## 4. Designing Role- and Condition-Based Permissions

### 4.1. Illustrative Responsibility Matrix

| Role | Propose Replay | Author Draft Rule | Approve Change | Publish Output |
| --- | --- | --- | --- | --- |
| Data viewer (*viewer*) | No | No | No | No |
| Operator (*operator*) | Yes, within assigned scope | No | No | No |
| Rule author (*rule author*) | May propose | Yes | Cannot self-approve own draft | No by default |
| Independent reviewer (*reviewer*) | Reviews per responsibility | Only if separately assigned | Yes, if independent of author | No by default |
| Release manager (*release manager*) | No by default | No by default | Cannot self-approve own release | Yes after all gates pass |
| Worker service account | Executes only scoped job token | No | No | Writes only candidate to designated sink |

This matrix is an **illustrative permission structure**, not a rigid mandate for every company. Small teams may combine certain roles, but must assess self-approval risks, oversight, and exception processes. Even a person holding multiple roles must not by default self-approve their own changes.

### 4.2. RBAC + ABAC: Roles Alone Are Not Enough

**RBAC** governs which actions a role can perform. **ABAC** checks request attributes such as `tenantId`, `datasetId`, `environment`, date ranges, data sensitivity, max record counts, candidate status, and approval expiration. For example:

```text
ALLOW RERUN when:
  actor holds OPERATOR role on the target dataset
  AND actor.tenant == job.tenant
  AND input_cut is pinned and durably recorded
  AND environment is within actor's permissions
  AND (non-production OR valid approval exists for this exact scope/job)

ALLOW PUBLISH when:
  actor holds PUBLISHER role on the target dataset
  AND candidate passed testing and reconciliation
  AND candidate/rule/input did not change after approval
  AND approver is valid and independent of both author and publisher
  AND approval has not expired or been revoked
```

Enforce permission checks **before enqueueing commands** and **at execution time of sensitive steps**. Passing a check when creating a job does not mean the token remains valid hours later when the job runs. Backends must never trust client-supplied `role`, `tenantId`, `checksPassed`, or `approved=true`; retrieve these from identity/authorization services and trusted state stores.

### 4.3. Permissions for Workers and Compute Nodes

The orchestrator may read policies and create jobs, whereas workers need only least privilege: reading the right dataset/source cut, reading the pinned rule version, writing to that job's **candidate** area, and writing checkpoints in its namespace. Workers do not need tokens to edit source rules, approve releases, or switch `active_version`. In multi-tenant pipelines, namespaces, encryption keys, paths/object prefixes, tables, and DB privileges must enforce tenant isolation at the storage layer in addition to code checks.

Identify service accounts by workload, issue short-lived credentials where feasible, and support revocation and rotation. Never share one DB admin account across source reads, transforms, and publication. Never write secrets or tokens into error logs, checkpoints, or output files.

## 5. Controlling Rerun Permissions (Replay/Backfill)

### 5.1. Explicitly Defining Rerun Requests

A replay request should produce an immutable specification containing at least:

```yaml
operationId: rerun-sales-2026-11-29-01
tenantId: tenant-a
datasetId: daily-revenue
environment: production
inputCut: snapshot-2026-11-29-00
eventTimeRange: "2026-09-01T00:00:00Z/2026-11-29T00:00:00Z"
ruleVersion: revenue-rules-v14
target: candidates/rerun-sales-2026-11-29-01
reason: "Recompute after REFUNDED filtering correction"
```

This is an example of **request metadata**, containing no credentials. Real environments should add approver, CPU/memory quotas, timeouts, allowed data sensitivity, max partitions, retry policies, and rollback anchor. Signed/approved fields must be canonicalized and hashed consistently; **never** approve a loose JSON/YAML request and let workers swap `inputCut`, `ruleVersion`, or `target`.

### 5.2. Pre-Replay Gates

1. **Scope:** actor is authorized to read data for the requested `tenantId`, `datasetId`, time range, and environment; forbid full-history replays when a subset suffices.
2. **Purpose and ticket:** document reason, source of discrepancy, outputs to fix, and business owner.
3. **Snapshot/offsets:** pin source snapshots or partition offset vectors; keep inputs and rule versions fixed throughout the job.
4. **Resource plan:** estimate record counts, CPU, heap/state, network, sink capacity, and batch size; use quotas, rate limits, backpressure, and scheduling to protect production.
5. **Write target:** replays write a new `candidate` keyed by operation ID; never overwrite live serving outputs directly.
6. **Approval:** for sensitive/production scopes, record approver, request digest, TTL, and single-use or reuse constraints.
7. **Rerun safety:** each operation ID needs idempotency, job state tracking, and explicit retry/resume behavior.

Do not guard only `POST /rerun` APIs; guard schedulers, internal CLIs, and worker queues too. A job pushed directly to a queue without a valid approval record must still be rejected.

### 5.3. Replays, State, and Mid-Run Failures

For incremental processing, checkpoint selection must align with the input cut and rule version. For example, per-customer aggregate state from rule v13 is **not automatically compatible** with rule v14 changing how `REFUNDED` is filtered. Rebuilding state from an initial snapshot, replaying from an earlier point, or running a verified migration may be needed. Replaying from old offsets onto state that already includes those events can double-count; rewinding offsets after a rule change does not automatically undo prior state.

**Authorized replay** and **accurate replay** are independent requirements. Orchestration permissions do not replace testing deduplication, scoped exactly-once semantics, sink transactions, watermarks, late-event policies, or output reconciliation against full recomputation.

## 6. Controlling Rule Modification Permissions

Rules may be Java code, YAML/JSON configs, filter expressions, join definitions, schema transformations, or SQL. Any change can alter selected source records, dropped fields, units, key definitions, windows, and emitted outputs. Safe workflows separate **authoring drafts** from **activating production versions**.

### 6.1. Versioned Change Workflow

```mermaid
flowchart LR
    A[Propose change] --> B[New immutable rule version]
    B --> C[Code/policy review]
    C --> D[Test with fixtures and representative data]
    D --> E[Build/sign digest + record lineage]
    E --> F[Generate candidate via replay or incremental]
    F --> G[Independent reconciliation]
    G --> H[Release approval]
    H --> I[Conditional active version switch]
```

Store rules as **versioned artifacts with checksums/digests**, recording author, change request, timestamp, and linked tests/approvals. Approved versions must be unmodifiable in place: changing a single byte must yield a new version/digest and re-trigger required testing and approvals. Depending on infrastructure, use Git, CI, immutable artifact repositories, and digital signatures for provenance.

### 6.2. Pre-Approval Rule Checks

| Check Area | Practical Questions |
| --- | --- |
| Data contract | How does the rule handle `null`, numeric types, timezones, bad records, and old/new schemas? |
| Business results | Do per-key aggregates, filter rates, output row counts, duplicates, and join cardinality change as expected? |
| Data security | Could the rule access sensitive fields, route data to another sink, or bypass redaction policies? |
| Performance | Could the new rule trigger join explosions, unbounded state/TTL growth, missing backpressure, or quota overruns? |
| Recovery | Is the new rule compatible with checkpoints/state, migrations, dedup IDs, and replays? |
| Auditing | Are rule digest, source cut, test run ID, approver, and change reason linked? |

When "rules" are user-configured expressions, never execute arbitrary Java/SQL in workers holding broad data access. Use a constrained rule language, field/function allowlists, schema checks, CPU/memory bounds, and dataset-scoped authorization. For SQL, enforce table/column privileges, parameterized queries, and write restrictions; homegrown parsers or sandboxes are not safe by default on sensitive data.

### 6.3. When Is Backfill Needed After a Rule Edit?

- Changing key normalization means historical data may sit under old keys, requiring recomputation or reconciled state migration.
- Changing filters means previously included or omitted records must be recomputed over the affected window.
- Changing window/late-event policies requires identifying affected historical windows and when results become final.
- Changing lookup table joins requires pinning lookup versions / as-of times during recomputation.
- Changing only report presentation while preserving the data contract may not require source reruns, though the publish path still needs testing.

A new rule version must **never** automatically alter published outputs without candidate generation, reconciliation, and release steps.

## 7. Controlling Result Publication Permissions

**Publication (publish)** is the moment consumers begin seeing a result version. It is more consequential than a worker finishing a file/table write, because dashboards, services, and business decisions can change simultaneously.

### 7.1. Lifecycle of a Candidate

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> RUNNING: authorized replay
    RUNNING --> CANDIDATE: processing complete
    CANDIDATE --> VERIFIED: tests + reconciliation pass
    VERIFIED --> APPROVED: independent reviewer approves digest
    APPROVED --> PUBLISHED: publisher switches pointer conditionally
    CANDIDATE --> REJECTED: verification failed
    VERIFIED --> REJECTED: discrepancy detected
    APPROVED --> REJECTED: approval expired/revoked
    PUBLISHED --> SUPERSEDED: another version published
```

Store outputs at **immutable locations**, such as `reports/daily-revenue/versions/v14-run-025/`. Candidate files/objects or tables are verified for checksums, record counts, key counts, per-group totals, error counts, freshness, and lineage. Approved candidates cannot be edited in place; fixing a candidate produces a new digest requiring re-approval.

### 7.2. Minimum Publication Gates

1. Confirm the candidate was produced from pinned **input cut** and **rule digest**.
2. Verify completion with zero partial partitions/files; state and checkpoints reached required states.
3. Reconcile against an oracle/baseline or prior version; document intentional deltas and acceptable tolerances.
4. Check data policies: access zones, sensitive fields, retention, encryption, read rights, and sharing permissions on the output.
5. Verify independent approval matching the exact `tenantId`, `datasetId`, `candidateDigest`, rule version, and expiration.
6. Confirm the publisher currently holds permission; re-verify rights immediately before flipping the release pointer.
7. Publish via **atomic or conditional operations** (e.g., DB transaction, pointer compare-and-swap) so readers observe one complete version.
8. Audit previous/new versions and support safe rollback to a previously verified version if needed.

A common pattern: the job writes only `candidate v14`, verification marks v14 passed, and the publish transaction updates `active_version` from `v13` to `v14` **only if** active is still v13. If another release already updated the pointer, the operation fails cleanly for re-evaluation, preventing concurrent publishers from overwriting each other (*lost update*).

Rolling back a pointer restores what new queries see, but **does not automatically recall** emails, API calls, or downstream exports that already consumed the bad version. Version each data emission and maintain correction/reconciliation procedures with consumers.

## 8. Java 17: Backend Authorization Check Example

This sample illustrates a **permission decision policy**, decoupled from controllers and databases. Permissions are never inferred from user-submitted request data. In real systems, `Principal` must be built from verified authentication, while `Approval`, verification status, and `inputPinned` come from protected state/approval services.

```java
package example.processing.security;

import java.time.Instant;
import java.util.Objects;
import java.util.Set;

public final class ProcessingPolicy {
    private ProcessingPolicy() {}

    public enum Role { OPERATOR, RULE_AUTHOR, PUBLISHER }
    public enum Action { RERUN, EDIT_RULE_DRAFT, PUBLISH }

    public record Principal(String userId, String tenantId, Set<Role> roles) {
        public Principal {
            Objects.requireNonNull(userId, "userId");
            Objects.requireNonNull(tenantId, "tenantId");
            if (userId.isBlank() || tenantId.isBlank()) {
                throw new IllegalArgumentException("Identity must not be blank");
            }
            roles = Set.copyOf(Objects.requireNonNull(roles, "roles"));
        }

        public boolean has(Role role) { return roles.contains(role); }
    }

    public record Resource(String tenantId, String datasetId,
                           boolean production) {}

    // Created/stored by a trusted approval service, never accepted directly
    // from request bodies. operationDigest binds both scope and content.
    public record Approval(Action action, String tenantId,
                           String datasetId, String operationDigest,
                           String approverId, Instant expiresAt) {}

    public record Command(Action action, Resource resource,
                          String operationDigest, String initiatedBy,
                          boolean inputPinned, boolean verified,
                          Approval approval) {}

    public static boolean allowed(Principal actor, Command cmd, Instant now) {
        if (actor == null || cmd == null || now == null
                || cmd.action() == null || cmd.resource() == null) {
            return false; // deny by default
        }
        Resource resource = cmd.resource();
        if (!Objects.equals(actor.tenantId(), resource.tenantId())
                || resource.tenantId() == null
                || resource.tenantId().isBlank()
                || resource.datasetId() == null
                || resource.datasetId().isBlank()
                || cmd.initiatedBy() == null
                || cmd.initiatedBy().isBlank()
                || cmd.operationDigest() == null
                || cmd.operationDigest().isBlank()) {
            return false;
        }

        return switch (cmd.action()) {
            case EDIT_RULE_DRAFT -> actor.has(Role.RULE_AUTHOR)
                    && actor.userId().equals(cmd.initiatedBy());

            case RERUN -> actor.has(Role.OPERATOR)
                    && cmd.inputPinned()
                    && (!resource.production()
                        || validApproval(actor, cmd, now));

            case PUBLISH -> actor.has(Role.PUBLISHER)
                    && cmd.inputPinned()
                    && cmd.verified()
                    && !actor.userId().equals(cmd.initiatedBy())
                    && validApproval(actor, cmd, now);
        };
    }

    private static boolean validApproval(
            Principal actor, Command cmd, Instant now) {
        Approval approval = cmd.approval();
        Resource resource = cmd.resource();
        return approval != null
                && approval.action() == cmd.action()
                && Objects.equals(approval.tenantId(), resource.tenantId())
                && Objects.equals(approval.datasetId(), resource.datasetId())
                && cmd.operationDigest() != null
                && !cmd.operationDigest().isBlank()
                && Objects.equals(approval.operationDigest(), cmd.operationDigest())
                && approval.approverId() != null
                && !approval.approverId().isBlank()
                && approval.expiresAt() != null
                && approval.expiresAt().isAfter(now)
                && !approval.approverId().equals(cmd.initiatedBy())
                && !approval.approverId().equals(actor.userId());
    }
}
```

Protective intents in this example:

- `EDIT_RULE_DRAFT` permits only creating/editing **drafts** initiated by the author; activating rules for production requires separate review, build, and release workflows.
- `RERUN` in production requires an operator, pinned inputs, and an approval bound to the exact digest/scope; non-production still requires matching tenant and a pinned input cut.
- `PUBLISH` requires a dedicated role, verified candidate, and an approval independent of both initiator and publisher.
- Expired approvals, tenant/dataset mismatches, digest mismatches, or missing fields result in denial.

**This is a pedagogical example, not a complete IAM system.** The code does not verify reviewer role/scope at the time approval was granted, does not check approval signatures/revocation/reuse, does not enforce fine-grained environment/dataset ACLs, and does not resolve concurrent publish races. Those belong in the authorization service, DB, and release workflow. `operationDigest` must be computed from a canonical representation of **all** sensitive parameters—including action, tenant, dataset, rule digest, input cut, candidate digest, target, and quotas; hashing only a job name is insufficient. `verified`, `inputPinned`, and `approval` must all be fetched/computed by the backend from trusted sources at execution time; client-sent booleans have zero security value.

## 9. Testing Critical Authorization Decisions

The JUnit 5 unit tests below illustrate permission checks. In real systems, add integration tests across APIs, schedulers, and worker queues to ensure the policy runs on **every** execution path.

```java
package example.processing.security;

import static org.junit.jupiter.api.Assertions.*;
import java.time.Instant;
import java.util.Set;
import org.junit.jupiter.api.Test;
import example.processing.security.ProcessingPolicy.*;

class ProcessingPolicyTest {
    private static final Instant NOW = Instant.parse("2026-11-29T03:00:00Z");
    private static final Resource PROD =
            new Resource("tenant-a", "daily-revenue", true);

    private static Principal person(String id, String tenant, Role role) {
        return new Principal(id, tenant, Set.of(role));
    }

    private static Approval approval(Action action, String digest) {
        return new Approval(action, "tenant-a", "daily-revenue",
                digest, "reviewer-1", NOW.plusSeconds(3600));
    }

    @Test
    void rerunRequiresScopePinnedInputAndProductionApproval() {
        Command job = new Command(Action.RERUN, PROD, "plan-abc",
                "author-1", true, false,
                approval(Action.RERUN, "plan-abc"));
        assertTrue(ProcessingPolicy.allowed(
                person("ops-1", "tenant-a", Role.OPERATOR), job, NOW));
        assertFalse(ProcessingPolicy.allowed(
                person("ops-1", "tenant-b", Role.OPERATOR), job, NOW));
        assertFalse(ProcessingPolicy.allowed(
                person("viewer-1", "tenant-a", Role.RULE_AUTHOR), job, NOW));
        assertFalse(ProcessingPolicy.allowed(
                person("ops-1", "tenant-a", Role.OPERATOR),
                new Command(Action.RERUN, PROD, "plan-abc",
                        "author-1", false, false, job.approval()), NOW));
    }

    @Test
    void publishRejectsSelfApprovalAndUnverifiedCandidate() {
        Principal publisher = person("publisher-1", "tenant-a", Role.PUBLISHER);
        Command good = new Command(Action.PUBLISH, PROD, "candidate-digest",
                "author-1", true, true,
                approval(Action.PUBLISH, "candidate-digest"));
        assertTrue(ProcessingPolicy.allowed(publisher, good, NOW));

        Approval self = new Approval(Action.PUBLISH, "tenant-a",
                "daily-revenue", "candidate-digest", "publisher-1",
                NOW.plusSeconds(3600));
        Command notVerified = new Command(Action.PUBLISH, PROD,
                "candidate-digest", "author-1", true, false, good.approval());
        Command selfApproved = new Command(Action.PUBLISH, PROD,
                "candidate-digest", "author-1", true, true, self);

        assertFalse(ProcessingPolicy.allowed(publisher, notVerified, NOW));
        assertFalse(ProcessingPolicy.allowed(publisher, selfApproved, NOW));
        assertFalse(ProcessingPolicy.allowed(
                person("author-1", "tenant-a", Role.PUBLISHER), good, NOW));
    }

    @Test
    void expiredOrWrongDigestApprovalIsRejected() {
        Principal publisher = person("publisher-1", "tenant-a", Role.PUBLISHER);
        Command wrongDigest = new Command(Action.PUBLISH, PROD, "new-result",
                "author-1", true, true,
                approval(Action.PUBLISH, "old-result"));
        assertFalse(ProcessingPolicy.allowed(publisher, wrongDigest, NOW));

        Command expired = new Command(Action.PUBLISH, PROD, "candidate-digest",
                "author-1", true, true,
                new Approval(Action.PUBLISH, "tenant-a", "daily-revenue",
                        "candidate-digest", "reviewer-1", NOW));
        assertFalse(ProcessingPolicy.allowed(publisher, expired, NOW));
    }

    @Test
    void ruleAuthorMayOnlyEditOwnDraft() {
        Principal author = person("author-1", "tenant-a", Role.RULE_AUTHOR);
        assertTrue(ProcessingPolicy.allowed(author,
                new Command(Action.EDIT_RULE_DRAFT, PROD, "draft-digest",
                        "author-1", false, false, null), NOW));
        assertFalse(ProcessingPolicy.allowed(author,
                new Command(Action.EDIT_RULE_DRAFT, PROD, "draft-digest",
                        "other-author", false, false, null), NOW));
    }
}
```

Unit tests are just the start. Add tests verifying that APIs ignore `tenantId`/role/approval sent in request bodies, worker token scopes cannot update `active_version`, and jobs whose permissions are revoked before execution are rejected even if already queued.

## 10. TOCTOU Checks, Concurrency, and Request Replay

An authorization check passing at time **T1** may no longer hold at time **T2** when the job executes. This is *time-of-check to time-of-use (TOCTOU)* risk. For example, a rule approved at T1 is modified before workers read it, or publication is approved for Candidate A while the pointer already moved before the publish statement executes.

Apply these guardrails:

1. **Freeze artifact identity:** reference rules, source cuts, and candidates by immutable version/digest rather than mutable `latest` paths.
2. **Re-authorize at execution time:** re-verify tokens, scopes, approval TTL/revocation, and candidate state right before sensitive actions.
3. **Conditional checks:** use database transactions and optimistic locking/compare-and-swap on `active_version`; prevent two publishes from overwriting each other.
4. **Idempotency:** assign each command a stable `operationId`; job tables record status, digest, and outcome. Retrying the same operation must never publish twice or double-apply data effects.
5. **Scope locking:** restrict concurrent jobs mutating the same dataset/window per policy; in distributed pipelines, only workers holding valid leases may write partition checkpoints/outputs.
6. **Prevent post-approval edits:** publish only the exact checksum approved by the reviewer; a single-byte change to output must invalidate approval.

Pseudo-SQL for switching the pointer against an expected version:

```sql
-- Inside a transaction verifying authorization and VERIFIED candidate status.
UPDATE report_publications
SET active_version = :new_version,
    generation = generation + 1
WHERE tenant_id = :tenant_id
  AND dataset_id = :dataset_id
  AND active_version = :expected_old_version
  AND generation = :expected_generation;

-- Treat publish as successful only when updated row count = 1 and transaction commits.
```

This illustrates the principle, not a complete transaction: the system must check candidate existence, exact checksum, `VERIFIED/APPROVED` state, ACLs, and approval version **within the strongest achievable transaction boundary** or equivalent cross-system coordination. Never assume publish failed merely because the client timed out; query status by `operationId` before retrying.

## 11. Auditing, Lineage, and Tamper-Evident Trails

A useful audit record answers: **who, did what, where, when, with which inputs/rules/outputs, approved by whom, allow/deny decision, and final outcome**.

| Audit Field | Example / Meaning |
| --- | --- |
| `eventId`, `operationId`, `correlationId` | Links request, job, approval, checkpoint, and publication |
| `actorId`, `serviceIdentity`, `roles/scopes` | Verified identity and permission context at decision time |
| `action`, `decision`, `policyVersion` | `RERUN`/`EDIT_RULE_DRAFT`/`PUBLISH`, ALLOW/DENY, and applied policy |
| `tenantId`, `datasetId`, `environment` | Affected resource scope |
| `inputCut`, `ruleDigest`, `candidateDigest` | Enables reproducing output and catching post-approval edits |
| `approvalId`, `approverId`, `expiresAt` | Approval evidence for that specific action |
| `oldVersion`, `newVersion`, `result` | Which pointer moved, success/failure, rollback details |
| `timestamp`, `reason`, `ticketId` | Timestamp, business justification, investigation trail |

Log both **denied requests** and **mid-run failures**—not only successful publications. Send audit logs to storage independent of worker and publisher privileges, with proper retention and tamper protections. Identifiers and digests usually suffice for audits; avoid placing PII payloads, credentials, tokens, or full customer records in logs. Hashes/checksums detect tampering when paired with trusted storage and key management; simply adding a checksum field to a log editable alongside the rest **does not** create tamper resistance.

**Lineage** links outputs to sources, schemas, rule versions, deployment code, and processing operations. When reconciliation fails, lineage pinpoints affected versions and backfill scopes. In multi-stage pipelines, store this metadata at the job/batch/partition and candidate level rather than duplicating raw payloads into every log line.

## 12. Specifics for Batch, Streaming, and Distributed Processing

| Pipeline Type | Sensitive Areas | Control Measures |
| --- | --- | --- |
| **Batch** | Reprocessing whole directories, overwriting CSV/Parquet or report tables | Source snapshots/manifests, immutable output prefixes, quotas, date-range approvals, manifest/pointer publish |
| **Streaming** | Rewinding offsets, clearing state, changing filters/windows at runtime | Source-cut/rule approvals, checkpoint versions, consistent recovery, idempotent state updates and replays |
| **Distributed** | Workers handling multiple tenants/partitions, expired leases, hot keys | Isolate identities and state namespaces, per-partition permissions, fencing tokens/leases, per-job/worker audits |
| **Multi-source joins** | Reference tables with sensitive data, unsynchronized versions | Per-source ACLs, consistent snapshot/as-of versions, output column limits, join lineage |
| **Windows/late events** | Published results updated after watermarks or new rules | Clearly mark provisional/final, window versions, correction/retraction policies, republish permissions |

Overload incidents also impact security and availability: overly broad replay permissions can spawn millions of tasks, blow out unbounded buffers, trigger backpressure, and stall live pipelines. Combine **per-actor/tenant quotas, concurrency caps, rate limits, dry-run estimation, and alerts**. Correct authorization without resource limits can still cause denial of service.

In every case, correctness checks remain mandatory: reconcile by key and time, detect missing/duplicate outputs, and verify record counts, monetary sums, and post-restart/replay results. Even an authorized user can run the wrong rule or snapshot.

## 13. Security Testing and Release Matrix

| Scenario | Expected Behavior | Evidence to Verify |
| --- | --- | --- |
| Viewer requests production replay | DENY | API, queue, and audit all reject |
| Tenant A operator requests Tenant B replay | DENY | No job created, zero Tenant B data read |
| Production replay lacks approval | DENY | Approval service holds no valid record |
| Approval matches dataset but wrong `inputCut`/rule digest | DENY | Full operation digest mismatch |
| Rule author self-approves rule | DENY | Separation-of-duties rule enforced |
| Publisher self-approves own candidate | DENY | Actor and reviewer must differ |
| Unreconciled candidate invokes `publish` | DENY | Candidate status is not VERIFIED |
| Rule/output modified after approval | DENY and require re-approval | New checksum invalidates prior approval |
| Approval expires or revoked before job runs | DENY at execution | Re-authorization in worker/publisher |
| Two publishers concurrently update `active_version` | At most one update wins | CAS/transaction, audit of other attempt |
| Lost response after publish transaction | Query status, idempotent retry | `operationId` never double-publishes |
| Compromised worker or forged queue task | Cannot alter rules/pointers or access other tenants | Account scope, admission check, token/lease |
| Backfill exceeds quota | Denied or throttled per policy | Quotas, rate limits, and backlog metrics |
| Rollback after bad release | Reverts to prior version via authorized step | Old/new version audit, downstream reconciliation |

For end-to-end testing, create a synthetic dataset with at least two tenants and two rule versions for the same event source. Have actors execute both permitted actions and deliberate violations of scope, expiry, digest, and reviewer independence. Verify: zero cross-tenant data access, only candidates written, `active_version` unchanged on DENY, complete audits, and accurate outputs after controlled retries/crashes.

## 14. Recommended Operations Workflow for Correcting Historical Figures

1. **Create request:** document calculation bug, affected datasets, old/new rules, and owner; never widen permissions out of habit.
2. **Author draft:** update rule under a new version, review, run unit tests for normalize/filter/join/group/window, test edge cases, and check sensitive-field access.
3. **Pin replay plan:** snapshot/offsets, partitions, time range, resource quotas, state migration, candidate target, and full request digest.
4. **Approve replay:** authorized reviewer confirms scope, risk, data, and resources; approval is time- and scope-bound.
5. **Bounded execution:** workers use job-scoped tokens, write immutable candidates, and record checkpoints/idempotency/audits and progress metrics.
6. **Independent verification:** compare candidate against oracle/full recomputation, analyze deltas per key/window, check completeness and privacy requirements.
7. **Approve release:** independent reviewer verifies exact rule/source/candidate digests and records time-bound approval.
8. **Safe publish:** publisher re-checks permissions, status, and digests, updates pointer via transaction/CAS, and records audit.
9. **Monitor and reconcile:** watch downstream consumers, latency, errors, and metrics; roll back or issue a controlled fix if needed.

Never delete candidates, job history, or old versions immediately upon success if retention, rollback, or audit policies require keeping them. At the same time, retaining data for governance does not mean keeping it forever: enforce retention/deletion rules and privacy requirements on source and output data.

## 15. Exercises and Self-Check Questions

**Exercise 1 — Permission matrix.** Build an RBAC + ABAC design for three datasets: public reports, internal orders, and sensitive data. Tabulate who may replay, author rules, approve, and publish in staging/production. Explain how multi-role users are handled.

**Exercise 2 — Artifact-bound approval.** An operator receives approval to replay Tenant A, snapshot S1, rule v3. Someone later swaps snapshot S2 or points output target at the live serving table. Identify which fields must invalidate the approval and propose an operation digest.

**Exercise 3 — Internal-path bypass.** The API checks roles, but the queue consumer does not re-verify. Describe how a forged message can bypass authorization and propose consumer admission checks, service-account tokens, and audits.

**Exercise 4 — Concurrent publication.** Two publishers both read `active_version=v13`, then try to publish `v14` and `v15`. Write the CAS predicate and describe what happens when one succeeds first.

**Exercise 5 — State and replay.** Rule v14 fixes the `REFUNDED` filter, while the checkpoint holds v13 state. Explain why reusing the checkpoint and merely rewinding offsets yields wrong totals; design a rebuild, reconciliation, and publish plan.

**Exercise 6 — Incident handling.** A published candidate is found missing late-arriving events. Describe the permissions required to produce a corrected version, audit records to preserve, and how to ensure downstream consumers know which version they used.

## 16. Implementation Checklist

- [ ] Replay, draft rule editing, approval, and publication have **separate permissions**, denying by default when conditions fail.
- [ ] Permissions are scoped by tenant, dataset, environment, historical range, and data sensitivity.
- [ ] Rule authors cannot self-approve or self-publish their own changes under separation of duties.
- [ ] Production replays bind input cut, rule version, target, quotas, purpose, and approval via a digest.
- [ ] Approved rules and candidates are immutable artifacts or integrity-verified before use.
- [ ] Backends and workers re-check permissions, approval expiry/revocation, and scope at execution time.
- [ ] Worker service accounts hold minimal read/write rights and cannot switch the active published version.
- [ ] Correctness, replay, checkpoint, window/join, and reconciliation tests pass before publishing results.
- [ ] Publication uses transactions/CAS/manifests so readers observe one complete version, with safe rollback.
- [ ] Retries by `operationId` do not double-apply; concurrent jobs never overwrite each other's state or output.
- [ ] Audits and lineage capture actor, approval, input cut, rule/candidate digests, and outcome while protecting sensitive data.
- [ ] Tested DENY behavior, cross-tenant isolation, expired approvals, tampered artifacts, concurrent publishes, and queue execution paths.

**Remember:** Protecting a data pipeline means controlling **the authority to change data**, from triggering reruns and editing rules to publishing an output version. Scoped authorization, independent approvals, immutable versions, output verification, and traceable audits keep data processing both trustworthy and recoverable when mistakes occur.
