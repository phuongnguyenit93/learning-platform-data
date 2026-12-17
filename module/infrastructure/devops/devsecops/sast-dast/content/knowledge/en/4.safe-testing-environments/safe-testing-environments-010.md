# Restoring Data, Cleaning Up Accounts, and Returning Environments to Baseline

## Lesson Objectives

In DevSecOps, a security testing session only truly ends when the system is **returned to an acceptable operating state**, test data and accounts are properly disposed of, scanning jobs have completely stopped, and the owner confirms the outcome. A finished ZAP report does not mean staging is clean: scanners can leave behind sessions, pending transactions, uploaded files, queued messages, or temporary records. Even when running only SAST with Semgrep or CodeQL, pipelines can still leave workspaces, artifacts, and sensitive snippets requiring governance.

For the **DEVSECOPS_SAST_DAST** module, distinguish clearly: **SAST** analyzes source code or intermediate representations and normally does not mutate running application data; **DAST** sends requests to a running application and can create new state or trigger unwanted side effects. Reading and verifying findings, triaging false positives, and embedding Semgrep, CodeQL, and ZAP into CI/CD must be paired with a safe, verifiable test wrap-up process.

After this lesson, you will be able to:

1. Define the **baseline state** to restore and identify all resources affected by a SAST/DAST run.
2. Choose among **restoring a backup/snapshot**, **selectively deleting test data**, and **rebuilding an ephemeral environment** based on isolation level and data type.
3. Revoke accounts, sessions, tokens, secrets, and temporary privileges created for testing while avoiding disruption to shared accounts.
4. Handle side effects outside the database—such as emails, queues, webhooks, object storage, caches, search indices, and third-party services.
5. Verify a clean environment with before/after evidence, report remaining exceptions, and automate cleanup in CI/CD.

## 1. What Does “Initial State” Mean?

In a security testing environment, **initial state** is not merely the contents of one database table. It is the complete operational state agreed upon **before testing begins**:

| State Category | Examples to Check | Common Mistakes |
| --- | --- | --- |
| **Business data** | Orders, test transactions, users, attachments, approval states | Deleting only the orders table while forgetting payments/refunds or child records |
| **Identities and sessions** | Test accounts, roles, permission groups, sessions, access/refresh tokens, API keys | Deleting a user while active tokens or service accounts remain valid |
| **Application resources** | Object storage files, caches, search indices, running jobs, queues | Restoring the DB while workers continue emitting events from queues |
| **Configuration and protections** | Feature flags, WAF/rate limits, firewall allowlists, logging, test proxies/agents | Forgetting to re-enable protections or remove temporary IP exceptions |
| **Infrastructure and services** | Containers, namespaces, cloud resources, callback endpoints, test DNS | Leaving test environments burning resources or still pointing to live systems |
| **Testing evidence** | Run ID, commit/build, scan reports, findings, audit logs, cleanup records | Wiping all logs alongside test data, losing audit traceability |

**It does not have to be a byte-for-byte restore.** In a shared staging environment, legitimate data may continue changing as other teams work. The goal is restoring a **defined, approved baseline**—preserving legitimate concurrent changes, removing test-induced side effects, and explicitly documenting any remaining exceptions.

Example: before DAST, staging holds 100 legitimate orders. The scanner creates 12 orders tagged for run `SEC-042`. Meanwhile, another QA team legitimately creates 3 orders. Restoring an old full-DB snapshot would erase QA’s 3 valid orders. On shared staging, deleting **strictly the 12 orders owned by the run** (after checking foreign keys and deletion permissions) is usually safer than a full restore. Conversely, a dedicated per-run ephemeral environment can be destroyed and recreated once evidence is saved.

### 1.1. Defining “Completed” Status

A testing session can transition to **CLEANUP_VERIFIED** when:

- All scanners, spiders, active scans, traffic-generating proxies/agents, scheduled jobs, and background tasks spawned by the test run have stopped.
- Test data has been deleted, restored, or intentionally retained under controlled decisions, with zero unresolved external actions.
- Temporary accounts and credentials are revoked or disabled; shared accounts and legitimate services remain unaffected.
- Runtime configurations and security protections match the recorded baseline or approved exceptions.
- The accountable owner has reconciled evidence, run smoke tests, and documented any remaining items.
- Required scan reports and audit evidence remain stored per policy, with secrets and sensitive data redacted or stripped.

If any condition is unmet, record **CLEANUP_PENDING** or **CLEANUP_FAILED** with an owner, impact summary, and remediation steps. Never mark “restored” solely because a cleanup script exited with code 0.

## 2. Analyzing SAST and DAST Impact Before Cleaning Up

Impacts vary by technique and configuration:

| Activity | Leftover Artifacts / State | Post-Test Action Needed |
| --- | --- | --- |
| **Semgrep SAST** | JSON/SARIF artifacts, logs, caches, workspaces, sensitive paths or code snippets | Retain needed reports, restrict read access, clean workspaces/caches per runner policy |
| **CodeQL SAST** | CodeQL databases, build/extraction outputs, dependencies, analysis artifacts | Store commit-linked results, clean intermediate databases, verify access and source storage |
| **ZAP passive/baseline** | History, sessions, auth data, traffic generated by spiders or API imports | Inspect generated requests; wipe sessions and sensitive artifacts; check app data |
| **ZAP active scan** | Created/modified/deleted data, transient errors, sessions, hits on sensitive endpoints, resource usage | Review data and config changes; handle side effects, compare baseline, smoke test |
| **Manual role-based testing** | Accounts, roles, order IDs, access tokens, test files, state transitions | Revoke privileges/tokens, remove owned records and links, verify authorization state |
| **IAST/agent testing (if used)** | Agents/instrumentation, runtime logs, agent-attached configs | Remove agents per procedure, restore configs, verify app health |

**DAST passive scanning** only analyzes observed traffic, yet **spiders, browser automation, or scripts generating that traffic** can still mutate application state. Therefore, a “baseline/passive” label never proves zero restoration is needed.

Pre-test documentation should specify each technique to run, what data it may create, and the planned rollback strategy. Cleanup belongs in the test plan upfront, not as an afterthought once tools stop.

## 3. Preparing Recovery Capability Before Scanning

### 3.1. Capture a Comparable Baseline

Before sending requests in a DAST or authorization test, record at minimum:

1. **Environment identity:** environment name, service, build ID, commit, infrastructure region, and key feature flags.
2. **Data scope:** databases/schemas, test tenants, object storage prefixes, queues/topics, search indices, and cache namespaces involved.
3. **Identities:** test accounts, roles, and expiration times; never store raw passwords, tokens, or private keys in reports.
4. **Recovery points:** valid snapshots/backups, timestamps, storage locations, verified restore capability, and owners; keep cross-datastore consistency in mind for multi-store systems.
5. **Pre-test footprint:** record counts per test tenant, test order/transaction states, resource lists, or checksums of authorized fixture sets.
6. **Operational state:** health checks, baseline error rates, baseline latency, active jobs, and stop-authority contacts.

You do not need to export live customer data to prove a baseline. Use **scoped metadata** such as record counts per synthetic tenant, fixture checksums, migration versions, and feature flag states under read-only authorization.

### 3.2. Assign a Unique Identifier per Test Run

Every run needs a non-colliding ID such as `SEC-042`. Data created by the run should carry a **run_id**, **test tenant**, **resource tag**, or unique prefix so cleanup targets it accurately.

~~~yaml
# Illustrative manifest, not a Semgrep, CodeQL, or ZAP configuration.
test_run:
  id: "SEC-042"
  environment: "staging-isolated"
  build: "B-101"
  owner: "AppSec team"
  started_at: "2026-12-15T20:00:00+07:00"
  allowed_tenant: "tenant-sec-042"
  resources:
    database_schema: "sec_test_042"
    object_prefix: "security-tests/SEC-042/"
    cache_namespace: "sec-test-042"
    accounts: ["buyer-sec-042-a", "buyer-sec-042-b"]
  restore_strategy: "remove test-owned resources after evidence capture"
  backup_reference: "BACKUP-EXAMPLE-042"
  cleanup_owner: "Staging operations"
~~~

This is an **illustrative manifest**; not every app supports separate schemas or record tagging. When no reliable mechanism separates test records from valid records, **never run broad delete commands** based on guesswork. Coordinate with the data owner to pick a safe restoration method.

### 3.3. Selecting Environments by Recovery Capability

Prefer in descending order of practicality:

1. **Dedicated ephemeral environments:** provisioned per run with synthetic data; entire namespaces/resources can be destroyed after saving evidence. Minimizes outward side effects.
2. **Dedicated staging for security testing:** equipped with snapshots/backups, resettable fixtures, mocked email/payments, and clear test accounts.
3. **Shared staging:** requires selective cleanup rather than destructive global restores; track concurrent activity and coordinate with operators.
4. **Production:** only when scope and authorization explicitly allow it; never use convenience resets/deletions. Requires impact-reduction controls and a separately approved plan.

Taking a backup is not enough: **restoration must be designed and tested** in an appropriate environment, with clear execution permissions, cross-service dependencies, and RPO bounds.

## 4. End-to-End Test Wrap-Up Workflow: From Stop to Acceptance

~~~mermaid
flowchart TD
    A["Testing finished or stop condition triggered"] --> B["Stop scanners, scripts, jobs, and new requests"]
    B --> C["Finalize run ID, capture minimal evidence"]
    C --> D["Compare changes against baseline/manifest"]
    D --> E{"Application state or external systems affected?"}
    E -->|Yes| F["Restore or compensate per approved plan"]
    E -->|No| G["Revoke temporary accounts, sessions, credentials"]
    F --> G
    G --> H["Restore configs and clean temp artifacts"]
    H --> I["Verify data + smoke tests + security controls"]
    I --> J{"Recovery criteria met?"}
    J -->|No| K["Log open items, notify owner, continue remediation"]
    K --> I
    J -->|Yes| L["Owner signs off and closes run"]
~~~

The workflow consists of six phases.

### Phase 1 — Halt New Side Effects

- Stop ZAP, spiders, active scans, browser automation, API test runners, and triggered scheduled jobs.
- Inspect retries, background tasks, webhook triggers, and pending job queues that could still fire actions after the scanner stops.
- For scheduled scan pipelines, pause the next run if it could collide with data currently being restored.
- Record stop timestamp, run ID, build, and reason: completed, window expired, incident, or emergency stop.

Killing the scanner process does not stop already-dispatched requests from executing in workers. Checking queues and async tasks is a separate mandatory step.

### Phase 2 — Capture and Preserve Necessary Evidence

Save Semgrep/CodeQL/ZAP reports, minimal logs for triage, test cases, mutations caused by the run, and incident records if any. Before long-term storage, redact tokens, cookies, passwords, user records, personal data, and unnecessary payloads.

**Preserving evidence** does not mean leaving test exploit payloads, credentials, or customer records in public artifacts. Scope evidence properly, restrict read access, enforce retention limits, and link to findings/issues. Never erase required audit logs in the name of “cleaning up” the environment.

### Phase 3 — Restore Data and Side Effects

Apply the chosen strategy per datastore; reconcile against the manifest and verify dependencies before deleting/restoring. On shared staging, scope cleanup strictly to the run/test tenant to avoid colliding with other runs.

### Phase 4 — Revoke Temporary Access and Resources

Disable dedicated test accounts, revoke run-issued tokens/sessions/keys, strip temporary privileges, and shut down test agents or debug proxies. Never delete shared accounts or keys used by other services without checking dependencies first.

### Phase 5 — Verify Post-Recovery State

Re-check key invariants: test data is gone, real users’/other teams’ data is intact, core business flows still work, protective controls are re-enabled, and no test jobs linger.

### Phase 6 — Hand Over and Close the Testing Session

Record cleanup status, evidence, verifier, timestamp, open exceptions, and remediation deadlines. If irreversible impacts occurred, explicitly document **what could not be restored** and escalate to the owner; never close a run labeled “environment restored to original state.”

## 5. Choosing the Right Data Recovery Strategy

No single restore command fits every situation. Three common approaches:

| Strategy | Best When | Key Conditions and Risks |
| --- | --- | --- |
| **Destroy/recreate ephemeral environment** | Infrastructure, data, queues, and storage are strictly run-isolated | Delete only correctly tagged/ID’d resources; confirm no shared volumes, networks, secrets, or external services |
| **Restore snapshot/backup** | Dedicated environment with no valid concurrent writes after snapshot | Verify consistency, dependencies, restore points, and permissions; stale snapshots erase legitimate concurrent edits |
| **Manifest-based selective cleanup** | Shared staging where test data carries clear run IDs / tenant IDs | Must understand foreign keys, events, audits, objects, queues; preview targets before deleting; avoid hitting other runs |

**Rolling back a SQL transaction** reverts changes inside that database transaction, yet **cannot undo** sent emails, invoked webhooks, published queue events, or external service calls. Likewise, restoring a database does not automatically sync object storage, caches, or search indices.

### 5.1. Controlled Database Cleanup

For synthetic data created strictly for a run:

1. From the manifest, list specific tables, entities, tenants, and IDs created by the test.
2. Trace relationships: order items, payments, audit records, attachments, event outboxes, and related entities.
3. Check concurrency: are any users or jobs actively writing to those records?
4. Run a **dry run**: count and list target IDs under appropriate read permissions.
5. Delete/restore only with proper authorization and data-owner sign-off; preserve audit trails per policy.
6. Verify afterward via row counts, relationships, fixture checksums, and smoke tests.

The pseudocode below illustrates safe reasoning, **not an executable script**:

~~~text
manifest = load_approved_test_manifest(run_id)
assert environment == manifest.environment
assert manifest.resources_are_test_owned
assert cleanup_authorized_for(manifest)

stop_new_test_requests(run_id)
verify_async_workers_quiesced(run_id)
capture_required_evidence_and_redact_secrets()

candidate_ids = preview_resources_owned_by(run_id)
review(candidate_ids, expected_counts, dependent_entities)
require_explicit_approval_if_shared_environment()

remove_or_restore_only_approved_resources(candidate_ids)
verify_no_test_owned_resources_remain(run_id)
verify_other_tenants_and_baseline_invariants_unchanged()
~~~

An illustrative verification query on a table carrying a `test_run_id` column:

~~~sql
-- Read-only query on a hypothetical table for before/after verification.
-- :run_id must be bound as a parameterized value by the application.
SELECT test_run_id, COUNT(*) AS test_rows
FROM test_orders
WHERE test_run_id = :run_id
GROUP BY test_run_id;
~~~

This query is useful only if the **table and `test_run_id` tag are genuine and reliable**. Never blindly convert it into `DELETE FROM orders WHERE ...` without understanding system semantics. Specifically, never delete mandatory business logs, real users’ data, or another QA team’s changes just to make counts look “clean.”

### 5.2. Restoring Non-Database State

| System | Possible Impact | Recovery and Verification Steps |
| --- | --- | --- |
| **Object storage** | Test uploads, exports, or synthetic malware files | Verify test prefix/tag, delete matching objects only, check versioning and active signed links |
| **Cache/session store** | Altered caches, active test sessions | Invalidate scoped keys/sessions; never flush entire shared caches |
| **Search index** | Test documents indexed | Delete/reindex specific tenant or run; verify search returns zero test records |
| **Queues/topics/outbox** | Unconsumed events, retries, dead-letter messages | Inspect messages, workers, retries, and emitted effects; handle intentionally without purging shared queues |
| **Email/SMS/push** | Messages dispatched externally | Cannot “unsend”; file incident, assess impact, enforce mocks/sinks next time |
| **Webhooks/third-party APIs** | Objects or transactions created on partner side | Use sandboxes and authorized cancel/compensating actions; verify state on both sides |
| **Job scheduler** | Test jobs scheduled to run post-test | Cancel exact job IDs, check schedules and generated results |
| **Feature flags and config** | Debug flags enabled, rate limits off, scanner allowlists added | Compare against saved baseline, restore approved settings, verify service behavior |

Restoring the DB while ignoring async side effects causes test data to “reappear”: after deleting rows, a retrying worker writes them back to the DB or index. Therefore, **stop emitters → drain/inspect pending work → restore → verify** is the essential sequence.

### 5.3. When Full Restoration Is Impossible

Some effects are irreversible: real emails sent, partner webhooks delivered, mandatory audit events that must remain, or test records ingested into aggregate reports.

In those cases, document:

- What occurred, when, by which run, and on which targets.
- What was restored, what could not be restored, and why.
- Impact assessment and follow-up owner; whether incident response applies.
- Compensating actions (where permitted), such as notifying recipients, correcting partner state, closing test keys, or filtering aggregate reports.
- Verification evidence and formal acceptance of remaining state by an authorized owner.

Never hide these exceptions behind a `cleanup_success=true` flag.

## 6. Cleaning Up Test Accounts, Tokens, and Access

Test identities span multiple layers: user databases, Identity Providers/SSOs, browser sessions, OAuth clients, API keys, CI secrets, service accounts, and scanner configs.

### 6.1. Inventory Before Revoking

| Identity Type | Questions to Answer | Safe Decommissioning |
| --- | --- | --- |
| **Test user accounts** | Per-run or shared across teams? Do they own lingering resources? | Confirm owner; disable/delete per-run accounts, clean owned data |
| **Temporary roles/privileges** | Were admin/debug rights added during testing? | Revoke privileges, reconcile against initial role matrix |
| **Access/refresh tokens** | Do tokens stay valid after disabling the user? | Revoke sessions/refresh tokens and verify system expiration behavior |
| **API keys/OAuth clients** | Were keys issued strictly for ZAP, scripts, or runners? | Revoke dedicated keys/clients; check dependent webhooks or integrations |
| **Service accounts/CI creds** | Ephemeral or powering shared pipelines? | Revoke only ephemeral creds; for shared ones, plan rotation with owner |
| **Allowlists/security exceptions** | Were scanner IPs whitelisted, WAF/rate limits bypassed, or auth disabled? | Remove exact temporary exceptions, restore policy, and verify via safe tests |

Order of operations depends on dependencies. Deleting a user before tracing their orders and uploaded files makes finding orphaned data harder. Typically: **capture manifest and evidence first**, disable impactful rights if urgent, clean dependent resources, then finish revocation and confirm sessions/credentials fail.

### 6.2. Do Not Disrupt Shared Accounts

Suppose ZAP used a `qa-shared` account shared across the QA organization. Deleting it post-scan breaks everyone else’s tests. Instead, check ownership records; if the scanner used dedicated sessions/tokens, revoke those sessions/tokens only. If shared credentials leaked into logs or need rotation, coordinate with the owner to update dependents on a controlled schedule.

**Disabling a user** does not always invalidate previously issued JWTs if services validate only signatures and `exp` claims. Understand your system’s actual revocation mechanism, token lifetimes, refresh flows, and session blocklists—never assume deleting a user record immediately kills all access.

### 6.3. Post-Revocation Verification

In the authorized environment, safely verify that logins and protected API calls using revoked test accounts are rejected per policy, while legitimate accounts still work. Store redacted request/response snippets as evidence—**never** save real tokens in tickets, chat, or reports.

## 7. End-to-End Example: Cleaning Up an Order API DAST Session

Suppose a team tests the staging Order API with **synthetic data** and approval for GET/POST on specific test endpoints. This is an illustrative scenario, not commands for a live system.

### 7.1. Before the Session

The team prepares a manifest:

| Property | Illustrative Value |
| --- | --- |
| Run ID | `SEC-042` |
| Environment | `staging-isolated` |
| Build/SAST commit | `B-101` / `abc1234` |
| Accounts | `buyer-sec-042-a`, `buyer-sec-042-b` |
| Test tenant | `tenant-sec-042` |
| Baseline data | 8 fixture orders, zero refund requests |
| Auxiliary resources | Object prefix `security-tests/SEC-042/`, cache namespace `sec-test-042` |
| Strategy | Cleanup by run ID and relationship checks, backed by valid backup |

Before testing, the team confirms mail/webhooks point to mocks, out-of-scope jobs are excluded, and ZAP’s endpoint list stays within approved bounds. Names and metrics are illustrative documentation examples.

### 7.2. During the Session

Semgrep and CodeQL analyze the backend at the specified commit. ZAP and manual tests create 4 new synthetic orders; an upload test adds 2 synthetic files; the tools spawn sessions and one outbox event for async processing. When an authorization anomaly is spotted, the tester captures minimal reproduction evidence rather than spawning extra records unnecessarily.

At stop time, the team records:

~~~text
Run SEC-042, observed effects (illustrative)
  scanner jobs: 1 ZAP + 1 API test job
  test orders created: 4
  test objects uploaded: 2
  application sessions: 2
  asynchronous events: 1 outbox event
  test accounts: 2
  source commit tested by SAST: abc1234
~~~

### 7.3. Post-Session: Evidence-Backed Cleanup Sequence

1. Stop ZAP and API test jobs, suppress auto-retries, check whether the outbox event was consumed or still queued.
2. Save Semgrep/CodeQL/ZAP reports tied to commit/build, redacting tokens and unnecessary data.
3. Confirm the 4 orders and 2 files belong strictly to run `SEC-042`; check order–file–event links.
4. Restore/delete authorized test resources, handle the outbox and related indices/caches; **preserve the 8 fixture orders intact**.
5. Revoke the 2 dedicated test accounts, sessions, and tokens; confirm other QA teams’ users remain unaffected.
6. Restore any temporary feature flags or exception configs; verify service health, error rates, and order reads using another valid test account.
7. Save the post-cleanup sign-off; if an event caused irreversible external effects, open an issue and log exceptions.

An acceptance record might look like:

~~~yaml
# Example cleanup report, not tool configuration.
cleanup:
  run_id: "SEC-042"
  environment: "staging-isolated"
  stopped_scanners: true
  preserved_evidence_reference: "REPORT-SEC-042"
  planned_test_orders_to_remove: 4
  verified_test_orders_remaining: 0
  planned_test_objects_to_remove: 2
  verified_test_objects_remaining: 0
  account_sessions_revoked: true
  outbox_checked: true
  baseline_fixture_orders_remaining: 8
  smoke_tests: "passed"
  exceptions: []
  status: "CLEANUP_VERIFIED"
  verified_by_role: "Environment owner"
  verified_at: "2026-12-15T22:30:00+07:00"
~~~

In real deployments, reconcile every field against actual evidence. Never pre-fill `passed` or `verified` without checking.

## 8. Automating Cleanup in CI/CD

When Semgrep/CodeQL run on pull requests and ZAP runs post-staging-deploy, pipelines must treat **cleanup as a first-class stage with its own status**. Scanner crashes, timeouts, job cancellations, or detected vulnerabilities must never leave test data behind silently.

~~~mermaid
flowchart TD
    A["Initialize run ID and test environment"] --> B["Capture baseline + manifest + recovery points"]
    B --> C["Run SAST/DAST within approved scope"]
    C --> D["Save reports and evidence safely"]
    D --> E["Cleanup whether scan passed, failed, or canceled"]
    E --> F["Reconcile manifest, data, credentials, config"]
    F --> G{"Recovery verified?"}
    G -->|Yes| H["Close run, release environment for reuse"]
    G -->|No| I["Mark CLEANUP_FAILED, notify owner"]
    I --> J["Quarantine environment from new runs, remediate manually"]
~~~

CI/CD `cleanup/finally/always` hooks help, yet remember: **a cleanup step is not guaranteed to run in every failure mode** (e.g., runner power loss or hard kill). Add periodic **reconciliation** for orphaned runs/resources based on ID, age, and ownership—still bound by authorized deletion scope.

### 8.1. Controls to Design

- **Explicit identification:** tag all ephemeral resources with run ID, owner, and TTL; never match solely by loose naming.
- **Idempotency:** running cleanup twice must not delete unrelated assets or introduce new side effects.
- **Dry-run preview:** list expected record/object counts and matching keys before deleting.
- **Least privilege:** runners hold cleanup permissions strictly over resources they own, never shared DB/namespace drop rights.
- **Concurrency isolation:** two DAST runs never mutate the same tenant/fixture simultaneously; shared staging coordinates by scope lock.
- **Preserve evidence first:** ensure SAST/DAST outputs survive ephemeral teardown, with restricted access and valid retention.
- **Visible failure:** cleanup failures must surface clearly on pipelines, issues, and dashboards rather than being masked by “scan success.”
- **Invariant verification:** run-owned record count equals 0, baseline invariants intact, tokens rejected, smoke tests pass.

### 8.2. Pseudocode Example for Scan-and-Cleanup Jobs

~~~text
run_id = new_unique_test_run_id()
manifest = provision_isolated_test_resources(run_id)
record_baseline_and_recovery_plan(manifest)

try:
    run_approved_sast_and_dast(manifest)
finally:
    stop_scanners_and_async_test_jobs(run_id)
    preserve_necessary_findings_without_secrets()
    cleanup_result = cleanup_only_run_owned_resources(manifest)
    verification = verify_baseline_invariants(manifest)

    if not cleanup_result.ok or not verification.ok:
        mark_run("CLEANUP_FAILED")
        prevent_reuse_of_affected_scope()
        notify_environment_owner_with_evidence()
    else:
        mark_run("CLEANUP_VERIFIED")
~~~

This pseudocode expresses logic only, **not directly runnable commands**. Real implementations must handle cases where `finally` never runs, logs are lost, or delayed scanner-triggered tasks outlive cleanup.

### 8.3. Separating Scan Outcomes from Cleanup Outcomes

| Scan Outcome | Cleanup Status | Review Interpretation |
| --- | --- | --- |
| Scan completed, no findings | CLEANUP_VERIFIED | Concludes only “no findings in scanned scope,” environment accepted |
| Scan found issues to fix | CLEANUP_VERIFIED | Retain findings for remediation; environment cleared for reuse |
| Scan failed mid-run | CLEANUP_VERIFIED | Report “scan incomplete,” yet environment is restored |
| Scan completed | CLEANUP_FAILED | **Testing session cannot be closed cleanly**; resolve lingering assets/effects |
| Scan hard-killed | CLEANUP_UNKNOWN | Reconcile state, confirm tools/jobs stopped, and recover safely |

This distinction matters because *how many bugs were found* and *whether the environment is safe afterward* are two independent criteria.

## 9. Handling Tricky Real-World Edge Cases

| Scenario | Risk | Mitigation |
| --- | --- | --- |
| Shared staging receives valid orders during test | Full snapshot restore erases valid data | Use manifests and selective cleanup; if restoring globally, coordinate with owner and freeze valid writes |
| Scanner stopped yet queue still retries | Test rows reappear after deletion | Inspect/stop workers and related messages before restoring |
| Test user deleted yet refresh token stays valid | Access persists after cleanup | Revoke sessions/tokens per system design; verify via controlled check |
| Test file cached in CDN/edge | Origin deleted yet cached copy remains | Purge/invalidate exact keys and respect TTL safely; never purge entire shared caches |
| Snapshot predates an important migration | Restore breaks schema/service compatibility | Verify schema version, point-in-time recovery limits, dependencies, and smoke tests |
| Real email or external webhook fired | Cannot roll back external event | Log incident, compensate if permitted, notify owner, fix mocks for next run |
| Runner disconnects before cleanup | Lingering ephemeral assets and credentials | Reconcile by run ID, age, and owner; verify before deleting |
| SAST artifact holds secrets in code snippets | Leaks via logs or reports | Inspect, redact, restrict access/retention; rotate exposed secrets per policy |
| Revoking shared credentials breaks CI | Other legitimate jobs fail | Check ownership and dependencies; rotate shared credentials on a planned schedule |
| Security settings altered for testing | Debug flags, allowlists, or disabled rate limits left behind | Diff against saved baseline, restore settings, and verify policy enforcement |

Whenever ownership of a resource is uncertain, **do not guess and delete**. Pause cleanup for that asset, mark status uncertain, and seek asset-owner verification.

## 10. Environment Handover Checklist Template

Use this checklist for manual tests, ZAP sessions, or CI/CD pipelines:

### Before Ending Testing

- [ ] Confirmed test scope completed or stop decision documented with reason.
- [ ] Recorded run ID, environment, build, test resource list, and accountable owner.
- [ ] Baseline/manifest, recovery plan, and backups (if needed) are in place.
- [ ] Mapped non-database dependencies: queues, webhooks, object storage, caches, indices, email.

### During Cleanup

- [ ] Run-owned scanners, CI jobs, browser automation, retries, and async tasks stopped.
- [ ] Reports/findings and required evidence saved, secret-redacted, and access-controlled.
- [ ] Previewed and verified list of records/objects/resources created by the run.
- [ ] Reverted strictly test data; preserved other teams’ valid records.
- [ ] Handled queues, indices, caches, files, scheduled jobs, and external effects.
- [ ] Revoked temporary accounts/roles/sessions/tokens/credentials.
- [ ] Restored security protections, logging, feature flags, and access exceptions to baseline.

### Verification and Handover

- [ ] Reconciled post-cleanup data against baseline and valid concurrent changes.
- [ ] Core functional smoke tests and health checks pass agreed criteria.
- [ ] Zero run-owned resources remain, or open exceptions are listed with owners.
- [ ] Security findings remain tracked; cleanup preserved testing audit trails.
- [ ] Recorded CLEANUP_VERIFIED/FAILED/UNKNOWN status with supporting evidence.
- [ ] Environment owner confirmed clearance for reuse, or requested quarantine.

## 11. Case Study Exercises

### Scenario A — Snapshots and Valid Data

Shared staging took a snapshot at 09:00. ZAP ran from 09:10 to 09:40 and created 20 test rows. During that window, another team created 5 valid records. A teammate proposes immediately restoring the 09:00 snapshot.

**Question:** should you do a full restore? What preconditions apply before acting?

**Hint:** restoring erases the 5 valid records. Verify whether data can be isolated by run ID/tenant, inspect relationships and side effects, and prefer selective cleanup if safe. Perform a global restore only with a plan, owner agreement, and a way to preserve or replay legitimate changes.

### Scenario B — Account Deleted Yet Token Still Active

A test account used a 60-minute JWT. After the scan, an operator deleted the user from the main table and marked cleanup complete. Ten minutes later, the API still accepts the old JWT.

**Question:** what step was missed?

**Hint:** verify how token authentication and real revocation work—such as revoking sessions/refresh tokens, denylists, or shortening token lifetimes; test whether altering the user record actually invalidates tokens. Safely confirm the token can no longer hit protected endpoints, and never store the JWT in reports.

### Scenario C — Test Data Reappears

The team deleted test orders and uploaded files, yet minutes later test orders reappeared in the search index. An outbox event was still retrying.

**Question:** why was the earlier cleanup incomplete, and in what order should you fix it?

**Hint:** the queue/outbox remained an active state emitter. Inspect jobs and retries, halt new effects, process run-owned events under proper permissions, resync indices/caches, then run final verification.

### Scenario D — SAST Sends No Requests; Does It Need Cleanup?

Semgrep and CodeQL ran in CI without touching staging. Afterward, the workspace holds a CodeQL database and a report containing a code snippet with an old credential.

**Question:** what work still remains?

**Hint:** retain artifacts as needed for triage per policy, redact/restrict sensitive information, handle the exposed credential per secret-incident rules, and wipe intermediate runner data appropriately. No application DB rollback is needed if nothing altered it.

### Scenario E — CI Reports Scan Pass Yet Cleanup Fails

ZAP finished with zero new findings. Cleanup failed to delete the namespace because the runner lacked permissions; the pipeline still showed green.

**Question:** what is the accurate status, and what must the team do?

**Hint:** the scan may have succeeded, yet cleanup status is CLEANUP_FAILED or UNKNOWN until verified. Block reuse of the affected scope, notify the owner, revoke credentials if needed, and clean the namespace per manifest/authorization. Fix the pipeline so cleanup failures surface distinctly.

## Key Takeaways

**Stopping tests is only the beginning; verified restoration is the finish line.** Define a baseline, tag data with run IDs, stop impact sources, preserve necessary evidence, restore data and supporting services, revoke temporary identities/credentials, restore configurations, and accept via real verification checks. For Semgrep/CodeQL, cleanup focuses on workspaces, artifacts, and code access; for ZAP and DAST, inspect both runtime state and asynchronous side effects. Making cleanup a traceable outcome in CI/CD ensures security testing **never leaves an environment less safe than before it started**.
