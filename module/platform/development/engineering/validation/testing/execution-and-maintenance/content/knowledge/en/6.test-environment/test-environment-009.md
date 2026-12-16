# Cleaning Up Environments After Passed, Failed, or Cancelled Runs

A test run is not finished when the test runner returns a result. During execution, a pipeline may create containers, namespaces, virtual machines, temporary databases, fixture data, accounts, tokens, network rules, and observability resources. These resources must be properly reclaimed after completion to prevent leaks of data, credentials, costs, and shared capacity.

Environment cleanup (or teardown) is part of the testing lifecycle. The workflow must handle all three outcomes: passed runs, failed runs, and runs cancelled mid-flight. Good cleanup is safe to re-run, touches only resources owned by the run, preserves necessary evidence, and clearly reports what was deleted or left behind.

In testing operations, cleanup must coordinate with report collection, evidence archival, defect management, retries, and failure investigation. Deleting an environment too early can destroy data needed to reproduce a bug; keeping everything indefinitely causes environments to pile up and collide with future runs.

## 1. Cleanup Goals and Principles

Cleanup returns an environment to a defined state after a run while preserving information required for traceability. Key goals:

- **Releasing resources:** reclaim compute, containers, volumes, namespaces, temporary databases, and unneeded network resources.
- **Protecting data:** delete or isolate test data per retention policies, avoiding lingering sensitive data.
- **Revoking identities:** invalidate temporary tokens, credentials, accounts, and permissions.
- **Preserving evidence:** archive required reports, logs, traces, and artifacts before destroying the environment.
- **Restoring usability:** return shared resources to a clean state ready to serve the next run.
- **Traceability:** record created resources, cleanup actions, outcomes, and unresolved items.

A safe cleanup workflow adheres to seven principles:

1. **Explicitly scoped:** every temporary resource must bind to a unique Environment ID, Run ID, or namespace.
2. **Idempotent:** running cleanup multiple times causes no unexpected errors or accidental deletion of unrelated resources.
3. **Ordered:** collect evidence and resolve dependencies before deleting underlying infrastructure.
4. **Protected:** never delete shared environments, long-lived data, or resources outside granted scope.
5. **Time-bound:** resources preserved for investigation must carry an owner, reason, and expiry.
6. **Verified:** never treat cleanup as successful merely because the job ran; verify resources were actually reclaimed.
7. **Reported:** distinguish full success, partial cleanup, failure, and intentional preservation.

Cleanup is an operational step with its own outcome. A test status of PASS does not prove the environment was cleaned; conversely, a cleanup failure does not alter test case execution results, though it must be recorded as an operational issue.

## 2. Classifying Resources to Clean Up

Before designing cleanup, inventory all resources a test run may create or alter. Each category has a distinct lifecycle and reclamation method.

| Resource Group | Examples | Typical Handling |
|---|---|---|
| Compute | VMs, pods, containers, runners, serverless jobs | Stop and delete run-owned instances |
| Network | Load balancers, temporary IPs, security rules, DNS records | Remove configs or reclaim temporary resources |
| Storage | Volumes, temporary objects, caches, workspaces | Delete by namespace and retention policy |
| Database | Temporary databases/schemas, fixture tables, test records | Drop dedicated DB/schema or clean by Run ID |
| Dependent services | Queues, topics, buckets, service containers | Delete or reset run-created resources |
| Identities | Tokens, temporary service accounts, role bindings | Revoke temporary tokens, permissions, and identities |
| Applications | Deployments, temporary releases, feature flags | Uninstall deployments or restore saved config |
| Test data | Fixtures, uploaded files, simulated transactions | Delete, reset, or retain per policy |
| Observability | Log streams, temporary dashboards, traces, and metrics | Archive needed evidence, then apply retention |
| Execution tools | Browser sessions, processes, port forwards, local containers | Close sessions and terminate processes |

Not every resource used by tests is owned by the test run. For example, a platform team's shared database or message broker may purely be a dependency. Cleanup may only reset the data or namespace allocated to the run; never delete shared foundational services.

Classify resources into three tiers:

- **Ephemeral:** created specifically for one run and removable upon completion.
- **Shared but isolated:** shared services carrying per-run namespaces, tenants, schemas, or prefixes.
- **Persistent:** long-lived managed resources such as staging environments or artifact stores. Cleanup only reclaims temporary parts or restores altered state.

## 3. Tagging Identifiers and Ownership on Resources

Reliable cleanup begins at provisioning time. If resources lack identifiers and owners, determining which run owns which resource later becomes difficult.

Every temporary resource should carry minimal metadata:

| Attribute | Purpose |
|---|---|
| Environment ID | Identifies the environment |
| Run ID | Links to the test execution run |
| Build or commit | Identifies the version that created the resource |
| Owner | Responsible team or system |
| Purpose | Pull request, nightly, release, or investigation |
| Created at | Creation timestamp |
| Expires at / TTL | Maximum retention window |
| Cleanup policy | Delete immediately, retain evidence, or await action |
| Resource type | Namespace, database, VM, bucket, etc. |

Example resource labels:

~~~yaml
metadata:
  labels:
    managed-by: test-environment-pipeline
    environment-id: env-pr-482
    run-id: run-2026-0412-03
    owner: validation-team
    purpose: pull-request
    expires-at: "2026-04-12T18:00:00Z"
~~~

Values in this example are illustrative. Label names and expiration formats must conform to the deployment platform. If the platform does not support labels on every resource, maintain an inventory mapping Environment IDs to resource IDs in a location accessible during cleanup.

Never rely solely on resource names to authorize deletion. Names can collide or get reused. Cleanup should verify resource type, owner, Environment ID, and project/account scope before acting.

## 4. Designing the Environment Lifecycle

A test environment can transition through these states:

~~~text
REQUESTED
    |
    v
PROVISIONING
    |
    v
READY
    |
    v
RUNNING
    |
    v
COLLECTING_EVIDENCE
    |
    v
CLEANING
    |
    v
CLEANED
~~~

On failure or cancellation, the environment enters the corresponding handling branch:

~~~text
PROVISIONING / READY / RUNNING
          |             |
        FAILED       CANCELLED
          |             |
          v             v
   PRESERVE OR      COLLECT AVAILABLE
   COLLECT DATA       EVIDENCE
          |             |
          +------v------+
                 |
                 v
              CLEANING
                 |
          +------+------+
          |             |
          v             v
       CLEANED      CLEANUP_FAILED
~~~

States must have clear definitions:

- **READY:** the environment passed readiness checks.
- **RUNNING:** tests are actively using the environment.
- **COLLECTING_EVIDENCE:** results and artifacts are being archived.
- **CLEANING:** reclamation steps are executing.
- **CLEANED:** all resources within cleanup scope are verified reclaimed or handled.
- **CLEANUP_PARTIAL:** some resources were cleaned while others remain.
- **CLEANUP_FAILED:** cleanup could not complete and requires intervention.
- **PRESERVED:** the environment is intentionally retained for investigation with an owner and expiry.

Never transition to CLEANED if mandatory deletable resources remain unverified. When a shared dependency is kept by design, it is not leftover cleanup; clearly distinguish it in the inventory.

## 5. Cleanup Ordering

Cleanup order depends on architecture, though generally evidence must be preserved before deleting the resources that generated it.

A reference sequence:

1. Stop scheduling new work and block tests from further environment access.
2. Wait for in-flight tests to stop or finish per timeout policy.
3. Collect reports, logs, traces, screenshots, diagnostics, and final state.
4. Close sessions, processes, port forwards, and temporary connections.
5. Revoke temporary tokens, credentials, role bindings, and permissions.
6. Stop or delete deployments, containers, and compute resources.
7. Delete temporary databases/schemas, fixtures, and data per policy.
8. Reclaim temporary volumes, buckets, IPs, load balancers, and network resources.
9. Verify no run-owned resources remain.
10. Record the cleanup report and final status.

Some systems require different ordering. For example, the database must stay up while the test runner exports reports or diagnostic queries; therefore do not drop the database before evidence collection finishes. Where resources have dependencies, delete dependents before foundational components.

Break cleanup into small steps, each with its own status and outcome. If deleting a container fails, the pipeline can still revoke tokens or clean other independent resources, provided continuing does not lose needed data.

## 6. Cleaning Up After a Passed Run

Once tests finish and results are recorded, cleanup can usually run automatically per ephemeral environment policy.

Suggested sequence:

- Finalize test statuses and summary metrics.
- Save reports, logs, and required artifacts.
- Verify artifacts uploaded to storage and can be opened.
- Record Environment ID, Run ID, commit, dataset version, and configuration.
- Revoke temporary tokens or credentials.
- Delete ephemeral resources and run-scoped data.
- Verify resource state post-cleanup.
- Write the cleanup report and finish the pipeline.

Never delete artifacts before confirming upload succeeded. If artifact storage is unreachable, apply bounded retries or preserve the environment per policy to prevent losing evidence. Reports should separate test status from cleanup status, for example:

| Item | Status |
|---|---|
| Test execution | PASS |
| Evidence upload | PASS |
| Credential revocation | PASS |
| Ephemeral resource cleanup | PASS |
| Cleanup verification | PASS |

If tests PASS yet cleanup fails, the test outcome remains PASS; the overall run can be flagged as needing operational attention. Do not mask cleanup failures behind a green overall pipeline badge.

## 7. Cleaning Up After a Failed Run

When tests FAIL, determine what must stay for investigation and what can still be safely cleaned.

Before cleanup:

1. Save test reports and individual test case statuses.
2. Collect application, runner, database, and dependent service logs.
3. Save traces, correlation IDs, secret-scrubbed requests/responses, and needed screenshots.
4. Record build, commit, configuration, dataset version, and Environment ID.
5. Determine whether a defect already exists or needs filing.
6. Apply retention or deletion policy.

Two common choices exist:

- **Immediate cleanup after archiving evidence:** appropriate when artifacts suffice to reproduce the bug and ephemeral environments carry high cost.
- **Preserve for investigation:** keep the environment briefly so the team can log in, inspect state, or re-run tests. Requires owner, reason, access controls, expiration timestamp, and post-investigation cleanup.

Never preserve an entire environment simply because one test failed. Keep only resources needed for reproduction or investigation. Even when keeping a database or namespace, you can still revoke short-lived tokens, shut down runners, and remove unrelated resources.

Once the investigation window expires, the system must resume cleanup. An open defect does not automatically justify indefinite environment retention.

## 8. Cleaning Up When a Pipeline or Test Is Cancelled

Cancellation can happen via user-initiated Cancel, pipeline timeout, runner disconnect, server shutdown, or CI worker preemption. This is challenging because standard cleanup processes may no longer get a chance to execute.

Design must account for:

- **Graceful cancellation:** send stop signals so the runner stops picking up new tests and wraps up safe in-flight operations.
- **Cleanup hooks:** configure final steps to run even on failure or cancellation, within CI platform limits.
- **External cleanup controllers:** an independent job or service able to resume cleanup when the primary runner dies.
- **TTLs:** every temporary resource carries an expiration timestamp from creation.
- **Orphan sweepers:** scheduled jobs discovering expired resources or resources without active Run IDs and handling them per policy.
- **Idempotent teardown:** cleanup capable of resuming after mid-flight interruption.

A final pipeline stage often uses an always-run condition to gather artifacts and clean up:

~~~yaml
steps:
  - name: Run tests
    run: ./gradlew test

  - name: Upload test evidence
    if: always()
    run: ./scripts/upload-test-evidence.sh

  - name: Cleanup environment
    if: always()
    run: ./scripts/cleanup-test-environment.sh
~~~

This is a conceptual example matching certain CI workflow syntaxes. Actual cancellation behavior differs across platforms. Check cancellation mechanics and grace periods on your CI platform; never assume `always` is guaranteed to execute if a runner is lost or hard-killed immediately.

Upon receiving a cancellation signal, the runner should stop launching new tests, record CANCELLED status, archive whatever evidence is retrievable, and hand cleanup responsibility to a controller if unable to finish within the allowed window.

## 9. Cleanup Must Be Idempotent and Resumable

An idempotent cleanup operation can run repeatedly without producing unintended side effects. This is critical because pipelines may retry cleanup, operators may re-run manually, or controllers may resume after outages.

Examples:

- If a container is already deleted, the delete step records absent status and moves on.
- If a namespace does not exist, cleanup treats that goal as satisfied.
- If a token is already revoked, revoking again does not fail the entire cleanup.
- If an artifact was already uploaded, re-uploading does not silently overwrite older evidence.
- If a volume remains attached to another resource, cleanup stops at that step and reports the dependency instead of force-deleting.

Design cleanup around these principles:

1. Every step has deterministic inputs and verifiable outcomes.
2. Persist state after each completed step.
3. Verify resource existence and ownership prior to deletion.
4. Treat already-absent resources as acceptable outcomes.
5. Never swallow real errors like permission denied, dependency conflicts, or timeouts.
6. Support resuming from incomplete steps.
7. Log with Run ID and resource ID to prevent confusion across runs.

Never issue blanket delete commands without scope checks. Idempotent does not make broad deletion safe; it means operations are engineered to re-run safely within an explicit boundary.

## 10. Protecting Shared Resources

Some environments are shared across multiple test runs. Cleanup must delete only data or resources allocated to a specific run.

Isolation options:

- Dedicated namespace per Run ID.
- Dedicated database or schema.
- Dedicated test tenant or account.
- Dedicated prefix for object storage and queues.
- Fixtures with IDs embedding run or worker IDs.
- Leases or locks for resources that cannot be shared concurrently.

Before deleting shared resources, verify no other active run uses them. When resources are leased, cleanup only releases the run's own lease. Never drop shared databases, namespaces, or buckets merely because their names include "test".

If a cancelled run fails to release a lease, the system needs lease expirations and automated controller reclamation after verifying owner and usage state. Avoid immediate deletion on missed heartbeats when transient network blips could be responsible.

## 11. Handling Data, Artifacts, and Evidence

Cleanup must separate runtime data from evidence requiring retention.

| Component | Post-Test Action | Notes |
|---|---|---|
| Temporary fixtures | Delete or reset | Affect only run-owned data |
| Temporary databases | Drop or retain time-bound | Keep if needed for investigation and approved |
| Logs and traces | Upload then apply retention | Mask credentials and sensitive data |
| Screenshots/videos | Store per evidence policy | Check for personal info or secrets |
| Test reports | Retain per project policy | Link Run ID, commit, and test list |
| Database dumps | Store only with approved need | Encrypt, restrict access, and expire |
| Build artifacts | Per CI retention | Do not delete before investigation finishes |
| Secrets and tokens | Revoke or expire per policy | Verify access is no longer valid |

Upload evidence before deleting data sources. When keeping database snapshots to reproduce bugs, enforce expiration and restricted access. Snapshots can contain sensitive data, so apply encryption, masking, and retention identical to test data.

If evidence upload fails, record exactly which artifacts failed to save. Retry with bounds or transition the environment to PRESERVED if policy allows. Never mark cleanup complete when required data was deleted without a valid saved copy.

## 12. Revoking Temporary Credentials and Permissions

Environments may create dedicated tokens, client secrets, certificates, database users, or role bindings. During cleanup, revoke these credentials so access cannot persist after resources are deleted.

Checklist of items to review:

- Access tokens and refresh tokens issued for the test run.
- Service accounts or client identities scoped to the temporary environment.
- Temporary database users, passwords, or certificates.
- Role bindings, policy attachments, and bucket permissions.
- SSH keys, sessions, port forwards, or browser sessions.
- Secrets generated specifically for the namespace or run.

Revocation order must account for cleanup needs. For example, a database account may be needed to drop schemas; revoke it after database cleanup. Conversely, application tokens no longer needed for investigation can be revoked immediately after evidence collection finishes.

Record revoked credential aliases or IDs, timestamps, and outcomes. Never write secret values into cleanup reports. If revocation fails because the identity provider is unreachable, mark CLEANUP_PARTIAL or CLEANUP_FAILED and create a follow-up task; never assume deleting application resources automatically invalidates tokens.

## 13. Handling Cleanup Failures

Cleanup can fail too. Common causes:

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Permission denied | Cleanup job lacks rights or role was revoked too early | Use appropriately scoped cleanup identity and check revocation ordering |
| Resource still in use | Lingering volume mount, connection, lock, or dependency | Identify dependency, release it, then retry |
| Timeout | Slow platform API or resource stuck transitioning | Bounded retry with state checks before each attempt |
| Resource not found | Resource already deleted earlier | Verify scope and record absent if ownership matches |
| State lock conflict | Another pipeline is modifying the same state | Wait on lock or coordinate by owner; never break locks arbitrarily |
| Evidence upload failed | Artifact store or network unavailable | Retry; preserve evidence source per policy |
| Partial deletion | Some resources deleted, others remain | Resume from inventory and per-step states |
| Orphan resource | Pipeline died before recording cleanup | Use TTLs and orphan sweepers to detect |

Never retry infinitely. Each step requires retry counts, backoff, and time caps. Once thresholds are exceeded, log the error and transition state for operator handling.

Cleanup reports must distinguish:

- **CLEANED:** all in-scope resources processed and verified.
- **CLEANUP_PARTIAL:** some steps succeeded; lingering resources or permissions remain.
- **CLEANUP_FAILED:** unable to continue cleanup safely.
- **PRESERVED:** retained by intentional decision.
- **SKIPPED_BY_POLICY:** skipped because resources are shared or persistent and outside cleanup scope.

## 14. Orphan Cleanup and TTL Sweepers

An orphan resource is a temporary resource still alive after a run ended or died without complete cleanup. Orphans accumulate when runners are killed, pipelines cancel, webhooks drop, or deletions time out.

A TTL sweeper can run periodically to:

1. List resources labeled as managed by test pipelines.
2. Filter resources past their TTL expiration.
3. Check whether the Run ID or Environment ID is still active.
4. Inspect owner, purpose, and resource type.
5. Skip persistent resources or validly marked preserved resources.
6. Confirm no active consumers or leases remain.
7. Generate a cleanup plan or execute per approved policy.
8. Record results, errors, and leftover resource IDs.

Never delete based solely on creation age. An environment might be retained for investigation or long-running releases. Sweepers must check preservation status and labels, controlled expiry extensions, and owner metadata.

For resources lacking labels or inventory entries, never auto-delete based on name guesses. Route them to manual verification and fix provisioning so future runs carry complete metadata.

## 15. Cleanup in CI/CD

Pipelines should dedicate a cleanup stage reporting status independently from test execution. General flow:

~~~text
Provision environment
        |
        v
Run preflight and tests
        |
        v
Collect test results
        |
        v
Upload evidence
        |
        v
Decide preserve or cleanup
        |
        v
Revoke temporary access
        |
        v
Delete run-scoped resources
        |
        v
Verify no owned resources remain
        |
        v
Publish cleanup report
~~~

Key configuration points:

- Cleanup runs after both PASS and FAIL.
- On CANCELLED, cleanup continues via hooks, controllers, or sweepers if the runner dies.
- Evidence upload finishes before deleting sources.
- Cleanup uses its own timeout rather than sharing the test suite timeout.
- Cleanup failures never overwrite test case statuses.
- Resources receive owner, Run ID, and TTL immediately at provisioning.
- Pipelines support resuming cleanup from inventory on retry.
- Cleanup jobs hold sufficient identity rights strictly scoped to assigned resources.

In multi-stage pipelines, place cleanup at a level guaranteed to run after dependent stages conclude. If an environment is created in one job while tests run in another, pass Environment ID and cleanup authorization securely through pipeline artifacts or metadata.

## 16. Example Outcome-Based Cleanup Policy

Suppose an API suite runs in an ephemeral environment comprising a namespace, database schema, service deployment, and temporary tokens. A policy might specify:

| Test Outcome | Evidence | Environment | Credentials | Final Action |
|---|---|---|---|---|
| PASS | Upload reports and logs | Delete immediately | Revoke | Verify CLEANED |
| FAIL with sufficient evidence | Upload report, logs, traces | Delete per policy | Revoke | Link defect and CLEANED |
| FAIL needing reproduction | Upload available evidence | Preserve time-bound | Revoke or issue limited investigation creds | PRESERVED with owner and expiry |
| CANCELLED | Upload collectible data | Cleanup via controller/TTL | Revoke | CLEANED or CLEANUP_PARTIAL |
| Provisioning failed | Save provisioning logs | Delete partially created resources | Revoke issued creds | Verify zero orphans |
| Evidence upload failed | Retry or retain temporary source | Retain until saved or policy expiry | Keep minimum needed access | BLOCKED/PRESERVED time-bound |

This table is illustrative. Real policies must weigh data sensitivity, cost, reproducibility, and project evidence retention windows.

## 17. Cleanup Report Template

A cleanup report should identify which run was cleaned, which resources were handled, and what remains.

~~~markdown
# Environment cleanup report

## Run context
- Run ID:
- Environment ID:
- Commit / build:
- Test result: PASS / FAIL / CANCELLED / BLOCKED
- Cleanup started at:
- Cleanup completed at:
- Cleanup owner:

## Evidence
- Test report:
- Log / trace:
- Artifact upload status:
- Evidence retention policy:

## Resource inventory
| Resource ID | Type | Owner / Run ID | Action | Result |
|---|---|---|---|---|

## Credential and access
| Credential alias / identity | Action | Result | Timestamp |
|---|---|---|---|

## Cleanup verification
- Ephemeral compute:
- Namespace / database:
- Storage / network:
- Temporary access:
- Remaining resources:

## Final state
- CLEANED / CLEANUP_PARTIAL / CLEANUP_FAILED / PRESERVED
- Resources retained and reason:
- Owner:
- Expiry:
- Follow-up action:
~~~

Reports must contain no secrets, tokens, or unnecessary personal data. Resource IDs and aliases may be stored for traceability, with detailed access limited to authorized users.

## 18. Pre-Closure Checklist for a Run

~~~markdown
# Environment cleanup checklist

## Before cleanup
- [ ] Test execution reached a final status or CANCELLED
- [ ] Run ID and Environment ID are confirmed
- [ ] Test report and required evidence are collected
- [ ] Artifacts are uploaded and accessible
- [ ] Preserve/cleanup policy is applied

## Reclamation
- [ ] Temporary runners, processes, and sessions stopped
- [ ] Temporary tokens, credentials, and permissions revoked
- [ ] Run-owned deployments, containers, and compute handled
- [ ] Run-owned databases/schemas and fixtures handled
- [ ] Temporary storage, networking, and dependencies handled

## Verification
- [ ] Every resource ID has a cleanup outcome
- [ ] No run-owned resources remain outside the preserve list
- [ ] No temporary credentials remain usable outside policy
- [ ] Shared/persistent resources remain intact
- [ ] Orphans or cleanup failures have owners and follow-ups

## Reporting
- [ ] Cleanup report links Run ID and Environment ID
- [ ] Test status is separated from cleanup status
- [ ] Retained resources record reason, owner, and expiry
- [ ] Cleanup logs contain no secrets
- [ ] Final status is recorded in the pipeline
~~~

Adapt checklists to the environment type. For instance, shared environments must not require dropping an entire database; instead, verify the run's namespace or data was reset.

## 19. Sustaining Cleanup Workflow Quality

Cleanup must be tested and maintained just like provisioning and test execution. Useful operational metrics include:

- Cleanup success rate across all completed runs.
- Count and age of orphan resources.
- Mean time from test completion to resource reclamation.
- Partial or failed cleanup rate by resource type.
- Cost of lingering resources.
- Frequency of environment preservation for investigation and actual hold duration.
- Percentage of temporary credentials revoked on time.
- Artifact upload success rate prior to cleanup.
- Incidents where cleanup inadvertently impacted shared or persistent resources.

Periodically rehearse failure modes: test PASS, test FAIL, cancellation during provisioning, cancellation during tests, runner disconnect, artifact upload failure, and cleanup permission denied. Verify whether controllers or TTL sweepers resume cleanly.

When environment architecture changes, update inventories, deletion order, cleanup permissions, and retention policies. When adding new resource types, provisioning must register resource IDs and metadata so teardown knows how to handle them. Never introduce new resource types without lifecycle rules.

## 20. Essential Principles

A test run is closed only when the team knows the test outcome, where evidence is stored, which resources were reclaimed, and which remain by intentional decision. Cleanup must handle success, failure, and cancellation; be repeatable; protect shared resources; revoke credentials; and recover cleanly when runners disconnect.

Preserve the operational chain: **test end → collect evidence → decide preserve or delete → revoke access → clean scoped resources → verify → report and handle orphans**. When cleanup is designed from environment creation onward, teams reuse infrastructure safely, cut costs, and keep the evidence needed to diagnose bugs.
