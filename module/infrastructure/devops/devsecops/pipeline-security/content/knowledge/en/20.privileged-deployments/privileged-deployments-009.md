# Controlling Steps That Modify Data, Permissions, and Security Configurations

In the **DEVSECOPS_PIPELINE_SECURITY** module, a privileged deployment can do far more than swap an application version. It can modify production data, grant or revoke permissions, edit network policies, alter encryption configurations, change admission rules, update secret bindings, or adjust logging. These changes have broad blast radii and sometimes cannot be undone by redeploying a previous application version.

Therefore, pipelines must identify steps capable of modifying sensitive state or privileges and enforce appropriate controls before, during, and after execution. Every change needs a clear objective, scope, desired state, granted permissions, stop conditions, and recovery plan. Jobs receive only the permissions required for the exact resource and exact moment; approvals must bind to specific change plans; actual results must be reconciled against the plan and audited.

This lesson focuses on three high-risk change categories: data, access permissions, and security configurations. They can appear in migrations, IaC, Kubernetes manifests, IAM policies, database grants, secret managers, network rules, or security policies. Combined impact must be evaluated because a small configuration tweak can widen data access, while a data migration can alter how authorization is enforced.

## Learning Objectives

After this lesson, learners will be able to:

- Identify pipeline steps capable of altering data, permissions, or security configurations.
- Classify risk levels and determine appropriate approvals and separation of duties.
- Build change plans with explicit scope, before/after state, and stop conditions.
- Inspect data migrations for compatibility, backups, transactions, idempotency, and recovery.
- Evaluate IAM/permission changes against least privilege and detect unintended privilege expansion.
- Control security configuration changes via policy-as-code, review, and drift detection.
- Execute preflight checks, staged rollouts, monitoring, and post-change verification.
- Choose rollback, roll-forward, or restore according to change characteristics.
- Protect privileged credentials and retain complete audit trails for each action.

## 1. Identifying Sensitive Modification Steps

Not every deployment carries the same risk. Pipelines must distinguish read/check steps from steps modifying state or privileges.

| Category | Examples | Potential impact |
|---|---|---|
| Data changes | Database migrations, backfills, data transformations, retention purges, reindexing | Data loss, broken relations, altered semantics, or availability impact. |
| Permission changes | IAM roles/policies, database grants, Kubernetes RBAC, service account bindings, repository permissions | Privilege expansion, new access paths, or breaking required operational access. |
| Security configuration changes | Network policies, firewalls, TLS, encryption, admission controls, WAF, audit logging | Expanded attack surface, reduced detection capability, or service disruption. |
| Secret binding changes | Secret versions, workload identities, certificate mappings, key rotations | Services receiving wrong credentials, losing access, or leaking privileges. |
| Trust boundary changes | OIDC trust policies, runner groups, artifact registry permissions, deployment environment rules | New jobs or identities gaining access to privileged resources. |
| Guardrail changes | Security gates, policy exceptions, deny rules, approval requirements | Altering deployment acceptance criteria and control behavior. |

A single step can span multiple categories. For instance, a migration creating a new table and granting read access to a service account modifies both data and permissions. Altering a network policy can allow a new service to reach a database. Classify by actual impact, not merely filename or job name.

### Separating Check Steps from Execution Steps

Jobs analyzing plans, rendering manifests, or generating migration previews rarely need production write privileges. Execution jobs are what need credentials with modification rights. Separating them lets reviewers inspect the plan before privileged credentials are issued.

Never equip build/test or PR validation jobs with pre-loaded database admin, cloud admin, or `cluster-admin` privileges just because a later pipeline stage deploys.

## 2. Impact Assessment and Change Classification

Before approving, determine which data, identities, resources, and security controls the change affects.

A change assessment should answer:

- Which resources will be created, modified, deleted, or have permissions altered?
- Which data is read, written, transformed, deleted, or reclassified?
- Which identities/roles are added, revoked, or expanded?
- Which security controls change state, thresholds, or scope?
- Is there impact on other tenants, other services, or other environments?
- Is the change compatible with currently running application versions?
- Are there irreversible operations or potential downtime?
- Which permissions are needed, for how long, and by which identity?
- Which conditions require the pipeline to halt?
- Is recovery via rollback, roll-forward, or restore?

Reference classification:

| Level | Characteristics | Reference controls |
|---|---|---|
| Low | Narrow, backward-compatible, does not expand privileges or weaken security controls | Automated checks, owner review, and auditing. |
| Medium | Schema/config change affecting one service or requiring staged rollout | Peer review, staging/prod-like environment tests, service owner approval. |
| High | Major data changes, IAM scope, network exposure, encryption, authentication, or control planes | Security/owner approval, separation of duties, canary, monitoring, and tested rollback plan. |
| Emergency | Required to address an active incident or actively exploited vulnerability | Break-glass with independent approval, TTL, narrow scope, and mandatory post-incident review. |

Classification must reflect impact and blast radius. A single-line IAM policy change can be high-risk if it grants account-wide administrative privileges.

## 3. Change Plans and Desired State

Approvals are meaningful only when reviewers know precisely what will change. Every privileged change requires an immutable plan or verifiable snapshot.

Change plans should capture:

- Change ID, service, owner, and environment.
- Source commit, workflow revision, and artifact digest if applicable.
- List of affected resources, schemas, tables, roles, policies, or rules.
- Current state and desired post-change state.
- Semantic diff, not merely raw text diff.
- Migration/operation sequence and dependencies.
- Required permissions, executing identity, and TTL.
- Backup/snapshot or recovery point.
- Tests, validations, and success criteria.
- Monitoring, stop conditions, and rollback/roll-forward plans.
- Approval, change window, and expiry.

Plans must be generated from verified inputs and bound to specific commits/digests. If migration scripts, IAM policies, or manifests change after approval, re-evaluate. Never alter an approved plan to fit new contents without creating a new revision and audit trail.

## 4. Separation of Duties and Approval

Change authors should not control the entire path from writing a plan to approving and executing high-impact changes. Separation of duties reduces the risk of errors or malicious actions proceeding without independent inspection.

Responsibility model:

| Role | Responsibility |
|---|---|
| Change author | Proposes migration, policy, or permission change; explains goal and impact. |
| Service/data owner | Confirms business scope, compatibility, and data impact. |
| Security reviewer | Assesses privileges, trust boundaries, security controls, and blast radius. |
| Platform/database owner | Confirms execution feasibility, backups, capacity, locks, and recovery. |
| Approver | Accepts the specific change plan within scope/time window. |
| Deployment identity | Executes the exact plan with temporary privileges. |
| Auditor/incident reviewer | Inspects evidence and decisions after the change. |

Not every change requires every role. Policies should match approval rigor to risk level. For IAM admins, encryption keys, network exposure, or irreversible migrations, require reviewers independent of authors and accountable owners.

Approvals must bind change ID, plan digest, target, permission scope, and expiry. A generic approval state is insufficient to authorize arbitrary plans in a workflow.

## 5. Preflight Before Issuing Execution Privileges

Preflight verifies current conditions prior to granting privileged credentials.

Minimum checks:

- Exact repository, workflow, run, commit, and artifact digest.
- Exact environment, account, cluster, database, or namespace.
- Change plan has not expired and still matches approved contents.
- Approval covers required roles and has not been revoked.
- Security gates and artifact provenance satisfy policy.
- Backups/recovery points are completed if required.
- Database state, schema version, or IaC state has not made the plan stale.
- Identity/role and permission boundaries match scope.
- Maintenance window and concurrency locks are ready.
- Monitoring, alerts, and on-call responders are ready for high-risk changes.

If a mandatory condition cannot be verified, issue no credentials. Record `unverifiable` or `blocked` with reasons; never turn control-plane, backup, or policy-service errors into PASS.

## 6. Controlling Data Changes

Data changes are often harder to recover than application changes. A migration can alter schemas, transform millions of rows, delete data, rebuild indexes, or alter data access privileges.

Before execution, determine:

- Affected datasets/databases/schemas/tables and tenants.
- Estimated row counts and data size.
- Transformation rules and data validity constraints.
- Compatibility with old/new application versions.
- Locks, transactions, replication lag, and performance impact.
- Backups, snapshots, or point-in-time recovery.
- Safe re-runnability and idempotency.
- Post-migration data verification methods.
- Handling partial completion and malformed data.

Never use production data in test environments without justification and proper data protection measures. Test migrations using synthetic data or sanitized copies per policy.

## 7. Designing Safe Database Migrations

Migrations should be designed for compatibility and multi-step rollout, especially when applications run multiple replicas or cannot take full downtime.

A common pattern is expand-migrate-contract:

1. **Expand:** add new structures while keeping current application versions working; avoid immediate drops/renames.
2. **Deploy compatible code:** roll out code able to read/write both old and new schemas if needed.
3. **Migrate/backfill:** transform data in rate-limited, checkpointed, resumable batches.
4. **Verify:** check row counts, checksums, constraints, and business invariants.
5. **Switch:** shift the application to the new schema/fields after verification.
6. **Contract:** drop old fields/indexes only after all consumers have switched and separate approval passes.

Not every migration fits this model, yet it reduces reliance on single destructive operations.

### Transactions, Locks, and Batches

- Use transactions when supported by the database and change size permits.
- Assess lock durations and traffic impact.
- For large datasets, split into batches with checkpoints and rate limits.
- Design operations to be resumable without duplicating rows.
- Monitor deadlocks, replication lag, and disk capacity.
- Halt batches if error rates or invariants breach thresholds.
- Record row counts before/after and per-batch status.

Never assume all DDL is transactional across all database engines. Verify the exact engine's semantics and test against matching versions and configurations.

## 8. Backups, Restores, and Verifying Recoverability

Backups help only if they can be restored within required time and scope. Before high-risk migrations:

- Define recovery points and data scope.
- Verify backups completed, are encrypted, and have proper access controls.
- Confirm retention lifecycles will not purge them during the change window.
- Test restores in isolated environments on schedule.
- Measure recovery time and consistency.
- Identify who holds authority to trigger restores.
- Record backup references/IDs without logging access secrets.
- Check replication and downstream consumers before restoring.

For irreversible deletions or transformations, approvals must review the restore plan and expected recovery time. Never treat application rollback commands as data recovery plans.

## 9. Idempotency and Handling Partial Migrations

Jobs can time out after the database already applied part of a change. Blindly retrying can duplicate rows or corrupt state.

Design:

- Assign each migration an immutable ID/version.
- Record start, checkpoints, completion, and errors in a migration ledger.
- Check preconditions before execution.
- Use transactions or batch checkpoints.
- Mark complete only after postconditions pass.
- On retry, read the ledger and data state before proceeding.
- Halt if actual state matches no expected state.
- Maintain documented manual recovery procedures when data enters indeterminate states.

Do not rely solely on `IF EXISTS` object checks as an idempotency guarantee. Verify existing objects match expected schemas/definitions and corresponding data.

## 10. Controlling Permission and IAM Changes

IAM changes can create principals, widen roles, alter trust relationships, or grant access across many resources. Inspect semantic permission diffs and identify who can exercise the new privileges.

Inspect:

- Added/modified/removed principals.
- New action/resource scopes.
- Wildcard actions/resources and removed conditions.
- Trust policies, issuers, audiences, and subject conditions.
- Permission boundaries, organization policies, and deny guardrails.
- Assume-role or identity impersonation rights.
- Service account/token audiences and namespaces.
- Permissions to read secrets, sign artifacts, publish, or deploy.
- Lifetimes, session durations, and MFA/approval conditions.

Prefer explicit resource- and action-level permissions. Carefully scrutinize wildcards, admin rights, policy-editing rights, identity-creation rights, and audit/logging disablement rights.

### Permission Diffs Must Compute Effective Permissions

Raw policy diffs may fail to reflect effective permissions due to policy inheritance, group memberships, permission boundaries, explicit denies, organization policies, or trust relationships. Before applying, run appropriate policy simulators/analyzers and check related policy sources.

Never conclude permissions shrank solely because one statement was removed; another group or role might still grant equivalent access. Save effective permission analysis alongside change evidence.

## 11. Database Grants and Kubernetes RBAC Changes

Database grants and Kubernetes RBAC are often underestimated because changes appear local, yet they can expand data or cluster access.

Database permissions:

- Specify exact databases/schemas/tables and principals.
- Distinguish read, write, execute, create, alter, drop, and admin.
- Avoid granting owner/superuser privileges to applications.
- Separate migration identities from runtime application identities.
- Evaluate default privileges and inherited roles.
- Revoke old grants after verifying consumers have migrated.

Kubernetes RBAC:

- Specify namespace/cluster scope.
- Avoid `cluster-admin` when specific resources/verbs suffice.
- Check pod-creation rights that could mount secrets or `hostPath`.
- Evaluate permissions to create/edit RoleBindings and ServiceAccounts.
- Check `impersonate`, `bind`, `escalate`, `exec`, `port-forward`, and secret reads.
- Review service account token audiences and automount settings.

A role with only pod creation permissions can still lead to high privileges if pods can mount host paths or run under stronger service accounts. Evaluate privilege escalation paths, not just raw verb lists.

## 12. Controlling Security Configuration Changes

Security configurations encompass controls that permit, block, encrypt, log, or monitor activity.

Examples:

- Network security groups, firewalls, ingress/egress, and network policies.
- TLS versions, ciphers, certificate bindings, and trust stores.
- Encryption at rest, key policies, and key rotations.
- WAF, API gateways, rate limits, and authentication policies.
- Kubernetes admission policies, Pod Security, and security contexts.
- Audit logging, retention, alert routing, and telemetry pipelines.
- Secret manager policies, KMS permissions, and workload identity trusts.
- Branch protections, required checks, and deployment environment rules.

For each change, document which asset the control protects, which threat it mitigates, which control is replaced, and how to verify post-apply. If a change weakens a control, define compensating controls, expiration, and separate approval.

### Do Not Disable Controls Just to Make Pipelines Pass

Never bypass TLS verification, disable audits, widen firewalls, drop admission rules, or lower security gates solely to work around a deploy error without change review. If a control blocks a legitimate operation, identify root cause and adjust scope carefully. Emergency exceptions require expiry, owner, and post-incident review.

## 13. Policy-as-Code and Configuration Management

Security configurations should be managed as code for diffs, reviews, tests, and history. Yet residing in a repository does not automatically make changes safe.

Process:

- Store policies/configs in protected repositories.
- Use CODEOWNERS/reviewers for security-sensitive paths.
- Pin modules/providers/actions and dependencies.
- Validate schemas, syntax, and policy semantics.
- Run unit/negative tests covering allow/deny cases.
- Render final configurations for exact target environments.
- Produce semantic diffs and assess blast radius.
- Bind commits/digests and approvals to deployment requests.
- Apply via a dedicated identity and verify actual state.

Never let PRs modify production policies and use the same workflow to self-approve those changes. Changes to branch protections, required checks, or deployment approval rules must be governed by segregated administrative privileges.

## 14. Network, TLS, and Encryption Changes

Network/TLS/encryption changes can cause wide disruption or open protection gaps.

Networking:

- Specify source/destination, port, protocol, and direction.
- Avoid opening broad address ranges or egress without justification.
- Check rule precedence, routes, and network policy inheritance.
- Verify required services remain reachable.
- Monitor flow logs and reject counters after changes.

TLS/certificates:

- Verify certificate chains, SANs, expiry, and trust anchors.
- Confirm client/server TLS version compatibility.
- Deploy new certificates before revoking old ones when overlap is needed.
- Never disable verification to work around handshake errors.
- Check ingress, service-to-service, and outbound clients.

Encryption/keys:

- Identify data and resources using the key.
- Inspect key policies, principals, and permitted operations.
- Confirm backups/recovery and key availability.
- Test rotations in appropriate environments.
- Never delete/disable old keys until all consumers have migrated.
- Audit encrypt/decrypt usage and errors post-change.

## 15. Secret Policy and Trust Relationship Changes

Secret managers and workload identities sit at the center of pipelines. One policy change can let a new workflow read production secrets or alter audience/subject conditions.

Verify:

- Which repositories/workflows/refs may request secrets.
- Secret paths and environment mappings.
- Identity issuers, audiences, subjects, and claim conditions.
- Read/list/write/delete/rotate permissions.
- Lease TTLs and renewal policies.
- KMS key policies and secret encryption contexts.
- Audit events and alerts when secrets are accessed.
- Trust revocation when workflows/repositories lose authorization.

Never grant read access to an entire secret namespace to a deployment job that only needs one secret reference. Never put secret values into plans or logs; use references/versions and verify access audits.

## 16. Execution Sequence and Dependencies Between Changes

Data, permission, and configuration changes often depend on one another. Wrong ordering can cause outages or open overly broad privilege windows.

Examples:

- Create new database schemas before deploying code that uses them.
- Grant temporary migration permissions right before migrating and revoke afterward.
- Configure network paths before shifting traffic, keeping scopes tight.
- Create new secrets/certificates, deploy consumers, verify, then revoke old credentials.
- Enforce updated admission policies after workloads comply, if transitions require phasing.

Change plans should describe dependency graphs and checkpoints between steps. Never bundle all operations into one long job holding broad privileges. Split jobs by function, assigning each job its appropriate identity and passing states/evidence across contracts.

## 17. Issuing Privileged Access Only in Required Steps

Pipelines should use distinct identities for migrations, IAM updates, and security config updates. Each identity carries its own role/policy rather than one deploy token holding system-wide admin rights.

Separation example:

| Job | Permissions |
|---|---|
| Plan/render | Read state/configs; no apply or production writes. |
| Data migration | Migration rights on designated database/schema; no IAM/cloud admin. |
| IAM change | Rights to edit specific policies/roles per change plan; no app secret reads unless needed. |
| Security config | Rights to update designated rules/resources; no disabling audits or altering out-of-scope trusts. |
| Verification | Read-only checks of post-change state. |
| Cleanup/revoke | Revoke temporary leases/privileges and record receipts. |

Credentials are issued only after approval and preflight. Jobs must not self-escalate by editing role requests or altering target parameters. Brokers/control planes must enforce scopes taken from approval records.

## 18. Staged Rollouts and Canaries for Sensitive Changes

Changes with large blast radii should roll out in waves when supported.

Reference rollout:

1. Lab: test in sandbox environments.
2. Pre-production: use representative data/configs and run negative tests.
3. Canary: apply to a small tenant, shard, node pool, or resource group.
4. Observe: track errors, latency, access denials, policy violations, and audits.
5. Expand: scale out in batches as criteria pass.
6. Verify: reconcile actual state against the plan.
7. Close: revoke temporary rights, record change results, and update inventory.

For data migrations, canaries can target a subset of tenants or partitions. For IAM, target one service account first. For network/security policies, use dry-run/audit mode if supported before enforcing.

Never roll out broadly if canaries miss criteria. Define stop conditions before starting rather than improvising during failures.

## 19. Monitoring and Stop Conditions

During and after changes, monitor both service health and security posture.

Suggested indicators:

- Database latency, locks, replication lag, error rates, and row counts.
- Anomalous authorization denies/allows and access patterns.
- IAM policy simulation or effective permission diffs.
- Network flows, rejected connections, and new exposures.
- TLS handshake/certificate errors.
- Encryption/KMS failures and key usage.
- Admission denials, pod restarts, and workload security posture.
- Audit log ingestion lag or logging gaps.
- Secret access anomalies and unrevoked leases.

Stop conditions must be concrete—such as error rates exceeding thresholds, excessive replication lag, unexpected principals receiving permissions, broadened network exposure, or interrupted audit logging. Upon hitting stop conditions, halt remaining batches, safely revoke temporary rights, and escalate to review.

Never auto-roll back every change upon an alert. Assess applied states and effects before choosing rollback, roll-forward, or restore.

## 20. Rollback, Roll-Forward, and Data Recovery

Not every change rolls back symmetrically.

| Change type | Common recovery method | Notes |
|---|---|---|
| Application/config version | Roll back to previous revision | Confirm schema and config remain compatible. |
| IAM permissions | Revoke grants or restore policy revision | Check issued sessions/tokens and inherited rights. |
| Network rules | Restore prior rule set | Ensure intentionally blocked paths are not reopened. |
| TLS/certificates | Revert binding to prior valid certificate | Monitor expiry and trust chains; avoid reusing compromised keys. |
| Encryption/key policies | Restore policy or key routing per plan | Never disable/delete keys while dependent data exists. |
| Database schema | Forward-fix or backward-compatible migration | DDL/data transforms may not invert safely. |
| Data deletion/corruption | Restore/PITR or recover from backup | Data created after recovery point may be lost. |

Rollbacks must be designed beforehand and tested in appropriate environments. For irreversible migrations, prefer roll-forward/fix-forward or restores per recovery plans. Explicitly document RPO/RTO and potential data loss on restore.

### Rollback Privileges Are Also Privileged

Never grant blanket admin rights to default rollback jobs. Rollbacks can delete data, restore legacy permissions, or reopen insecure configs. Require separate approvals/identities and verify state before executing.

## 21. Post-Change Verification

After a job reports success, verify actual target state. Never rely solely on the output of the script that applied the change.

Verify:

- Schema/data versions and invariants post-migration.
- Row counts, checksums, constraints, and appropriate sample validations.
- Effective permissions and principal memberships.
- Security policy/config versions and live rules.
- Network paths/exposures and TLS/encryption states.
- Secret references/versions and lease/revocation statuses.
- Continuous audit log ingestion.
- Runtime service health and business transactions.
- Drift between desired state and actual state.

Verification jobs should use an independent read-only identity. If actual state differs from the plan, record drift and block closing the change until explained. Never let deploy jobs self-certify solely from local data they just wrote.

## 22. Migration Example with Preflight and Postconditions

Pseudocode illustrating separation of plan, execution, and verification. Actual commands depend on database engine and migration tools.

1. Load change ID and immutable migration plan.
2. Verify plan digest, target database, and approval.
3. Verify backup/recovery point and schema preconditions.
4. Request database migration lease from broker scoped to approved target, schema, and TTL.
5. Execute migration using defined batches/transactions.
6. Verify schema postconditions and data invariants.
7. Revoke lease and verify revocation status.
8. Record change outcome with plan digest and evidence.

This sequence is illustrative. Brokers must pull approvals and permission scopes from authoritative sources; never accept arbitrary privileges specified by migration scripts. If execution times out, check migration ledgers and database states before retrying. Never mark complete solely because a process returned exit code 0 if postconditions failed.

## 23. IAM Change Example with Policy Diff

For IAM, pipelines should render human-reviewable diffs and simulate effective permissions before applying.

Reference flow:

1. Render policies from reviewed source.
2. Validate schemas and principal/resource references.
3. Compute diffs between current and desired policies.
4. Detect wildcards, admin privileges, trust expansions, and audit-editing rights.
5. Run policy simulators/analyzers across relevant identities and resources.
6. Require security/owner approval per risk tier.
7. Issue JIT credentials scoped to updating exact policies/resources.
8. Apply the exact approved policy digest.
9. Re-read effective permissions and trust relationships.
10. Revoke credentials and save audit logs.

Never rely solely on raw text diffs. Policy inheritance, group memberships, permission boundaries, and explicit denies can make effective permissions diverge from a single policy file's contents.

## 24. Security Configuration Change Example

A network policy or admission policy change requires expected states and test cases.

Steps:

- Identify affected resources/namespaces/services.
- Document permitted/blocked traffic or behaviors.
- Render final configuration and validate policies.
- Run positive/negative tests in test environments.
- Check whether existing rules are shadowed or overridden.
- Approve change plan and target.
- Issue credentials scoped to updating the exact resources.
- Roll out via canary or batches.
- Inspect effective policies, traffic/logs, and service health.
- Revoke credentials and close the change record.

For active security controls protecting systems, changes lowering enforcement require compensating controls and expirations. If disabling a control to resolve an incident, record explicit risks, scope, accountable owner, and re-enablement timestamp.

## 25. Handling Failures in Pipelines or Target Systems

If a job fails mid-way through a privileged change:

1. Halt subsequent steps and grant no additional privileges.
2. Record step, command, request ID, lease ID, and last observed state.
3. Query target using a read-only identity to determine how far changes applied.
4. Reconcile audit events against the change plan.
5. Determine whether operations can safely retry or remain in a partial state.
6. Choose resume, roll-forward, rollback, or restore per recovery plan.
7. Revoke temporary credentials and check active sessions.
8. Preserve logs, plans, backup references, and evidence.
9. Notify owners/incident responders if data loss, privilege expansion, or security control outages occurred.
10. Close changes only once postconditions and audits are complete.

Never blindly retry migrations, IAM updates, or network changes. APIs may have executed operations even if runners timed out awaiting responses. Check state and idempotency before resubmitting.

## 26. Break-Glass for Emergency Changes

Emergency permission or security configuration changes may be needed during incidents. Break-glass must be engineered beforehand:

- Carry incident/change ID and emergency justification.
- Identify requester and independent approver.
- Use dedicated credentials with short TTLs and minimal scope.
- Specify exact targets/actions; never issue unbounded admin rights if narrower options exist.
- Record independent logs/audits and monitor sessions live.
- Enforce automatic expiration for temporary exceptions or rules.
- Revoke credentials and restore security controls as soon as conditions allow.
- Conduct post-incident reviews of diffs, data, permissions, and executed actions.

Never use break-glass to bypass routine reviews or repeatedly push poorly designed changes. Every exception requires an owner, expiry, and post-incident review.

## 27. Audit Evidence for Data, Permission, and Configuration Changes

Audits must reconstruct who requested, who approved, which identity executed, what changed, and the final state.

Retain:

- Change ID, plan digest, source commit, and workflow/run/attempt.
- Resource inventory and before/after states.
- Database migration ID/version, batches/checkpoints, and validation outcomes.
- IAM principals, policy digests, effective permission diffs, and simulator outputs.
- Security config resources, policy versions, and rendered digests.
- Approval ID, approver identity, timestamp, and expiry.
- Deployment identity, role/session/lease ID, scope, and TTL.
- API request IDs, target responses, and control-plane events.
- Backup/recovery point references and restore outcomes if applicable.
- Stop/rollback/roll-forward decisions and approvers.
- Post-change verification and drift results.

Never log secret values, tokens, or private keys. Audits must ship to systems independent of execution jobs; deployment identities must lack permission to delete their own logs.

## 28. Operational Metrics

Monitor both change quality and control effectiveness:

- Percentage of data/permission/security config changes with digest-bound plans and approvals.
- Count of privileged changes blocked due to plan/target/permission mismatches.
- Percentage of migrations with backup/restore tests and postconditions.
- Count of partial migrations, retries, and manual recoveries.
- Count of IAM changes creating wildcard/admin privileges or widening trust conditions.
- Count of security config changes lowering enforcement or causing logging gaps.
- Percentage of deployments using JIT credentials revoked on time.
- Time from change execution to post-change verification.
- Count of post-apply drift events detected.
- Break-glass count and on-time post-incident review rate.
- Count of change rollbacks/roll-forwards and root causes.

Do not optimize by artificially minimizing rollbacks or approvals. The goal is catching wrong changes before impact and ensuring controlled recovery when incidents happen.

## 29. Checklist for Controlling Steps That Modify Data, Permissions, and Security Configurations

- [ ] All jobs capable of altering data, permissions, or security configurations are explicitly classified.
- [ ] Change plans capture resources, before/after states, dependencies, targets, and success criteria.
- [ ] Plans/snapshots carry digests and approvals bound to exact change ID, target, action, and expiry.
- [ ] Authors, reviewers, approvers, and deployment identities are separated by risk level.
- [ ] Preflight checks verify source, artifacts, plans, targets, approvals, backups, and maintenance windows.
- [ ] Data migrations have compatibility plans, transaction/batch strategies, idempotency, and recovery paths.
- [ ] Backups/restores are verified; irreversible migrations have roll-forward/restore plans.
- [ ] IAM diffs are analyzed for effective permissions, trust policies, wildcards, and privilege escalation paths.
- [ ] Database grants and Kubernetes RBAC are narrowly scoped; runtime identities are separate from migration identities.
- [ ] Security configs use policy-as-code, reviews, negative tests, and inspected rendered outputs.
- [ ] Network/TLS/encryption changes create no protection gaps or loss of key recovery.
- [ ] Secret/trust policy changes carry owners, scopes, expirations, and audits.
- [ ] Privileged credentials are issued JIT only to the right job/resource/action and revoked post-use.
- [ ] Rollouts proceed via canary/batches where suitable; stop conditions and monitoring are pre-defined.
- [ ] Post-change verification reads actual states via an independent read-only identity.
- [ ] Failures/timeouts check target state before retrying; never blindly re-run non-idempotent operations.
- [ ] Rollback/roll-forward/restore require separate approvals and permissions; never assume rollback is always safe.
- [ ] Break-glass requires independent approval, TTL, scope, auditing, and post-incident review.
- [ ] Audits store plans, approvals, identities, permissions, request IDs, before/after states, and evidence.
- [ ] Negative tests cover privilege expansion, partial migrations, policy drift, target mismatches, and revocation failures.

If an item is unmet, record affected resources, data, permissions, or controls, along with owner, risk level, and prerequisites before execution. Prioritize changes risking data loss, administrative privilege expansion, weakened enforcement, or disabled auditing.

## Conclusion

Data, permission, and security configuration changes must be governed as privileged operations with explicit scope and desired states. Pipelines must generate immutable change plans, evaluate impacts, require appropriate approvals, check backups and permission diffs, and issue JIT credentials strictly to the right jobs and resources. Execute via batches/canaries where suitable, monitor stop conditions, and verify actual state with independent identities. When failures occur, check state before retrying and choose rollback, roll-forward, or restore according to change characteristics. Audits must link plans, approvals, identities, requests, before/after states, and recovery evidence. These controls reduce data loss, unintended privilege escalation, and weakening of protective layers during deployment.
