# When Reverting to an Old Version Makes Things Worse

Rollback is often viewed as the fastest escape from a faulty release: route traffic back to the prior stable version and restore familiar behavior. This helps when the old version remains compatible with current system state. However, in active systems, data, schemas, messages, configurations, and dependent services change while the new version runs. At that point, reverting to the old binary can trigger a new failure worse than the original one.

An old version that once ran reliably is not guaranteed to be safe against current state. It may fail to read new data, overwrite updated records, emit messages under obsolete contracts, drop a security patch, or prove incompatible with an upgraded dependency. When multiple components have partially transitioned, rolling back a single service alone can also produce untested version combinations.

Recovery decisions must evaluate **current system state**, not merely compare two artifacts. This lesson helps identify when rollback worsens the situation, choose between controlled rollback and forward-fix, and design releases so safe recovery paths always exist.

## 1. Rollback Does Not Always Reverse State

Rollback usually returns one component to a previous artifact or configuration. It does not automatically revert every related component to its pre-release state.

A single release may have altered multiple layers:

- **Application artifact:** binary, container image, package, or runtime.
- **Configuration:** environment variables, feature flags, secret references, routing, and policies.
- **Database:** schema, data, indexes, constraints, and migration history.
- **Messages/events:** published events, queued messages, consumer offsets, and processed data.
- **External systems:** payment providers, emails, webhooks, identity providers, and cloud resources.
- **Runtime topology:** replicas, service endpoints, connection pools, caches, and workers.
- **Security posture:** patches, permissions, certificates, signing keys, and trust policies.

Rolling back only the image while the database moved to a new schema leaves the system in a hybrid state. Reverting configuration while tokens or certificates rotated can strip clients of authentication capability. Reverting to an old consumer after a producer emitted new messages can fill queues with data the old consumer cannot parse.

Therefore, ask "is the old version compatible with current state?" before asking "how do we redeploy the old version?".

## 2. Distinguishing Rollback Layers

The word "rollback" can refer to different actions. Name the exact layer to avoid false expectations:

| Action | What Changes? | What Does Not Automatically Undo |
|---|---|---|
| Artifact rollback | Re-run old binary/image | Schema, data, and side effects |
| Traffic rollback | Route requests to old backend or pool | Already-run jobs and written data |
| Configuration rollback | Restore previous config values | Impacts already triggered by new config |
| Feature disable | Prevent feature branch from triggering again | In-flight requests and committed side effects |
| Database restore/reverse migration | Recover or convert data per separate plan | Valid transactions after the restore point may be affected |
| Message compensation | Repair or offset effects of processed events | Message history and external system impacts |

Some situations need only disabling a feature flag or shifting traffic. Some require artifact rollback. Others require keeping the current artifact and shipping a fix. Avoid full rollback just because one component failed when safer containment options exist.

## 3. Danger Case: Schema Changed Incompatible Ways

Database schemas are a common reason old binary rollbacks fail.

For instance, the new version:
- Dropped a column the old version still queries.
- Renamed a column or changed its data type.
- Changed constraints such that old write statements are rejected.
- Converted data into a new format unreadable by old code.
- Dropped a table or index required by the old version.
- Changed a field's semantics while keeping its name and type intact.

In such cases, the old binary may fail to start, error on queries, write corrupt data, or silently misinterpret values using legacy semantics.

For example: the new version converts order status from free text to an enum adding values like `PARTIALLY_FULFILLED`. The old version knows only `CREATED`, `PAID`, and `FULFILLED`. Reading new records causes the old version to error, skip statuses, or misprocess orders.

Before rolling back, check actual schema, migration ledger, written data, and whether new values have appeared. If breaking changes have already been applied, forward-fix is usually safer: keep the current schema, fix the new code to handle cases properly, or deploy a compatible adapter.

## 4. Danger Case: Data Written Under New Semantics

The schema may remain unchanged while data meaning changed. This incompatibility is harder to spot.

Examples:

- New version stores money in minor currency units; old version interprets values in major units.
- Timestamp fields switched from local time to UTC.
- A boolean field was reinterpreted as three states.
- Rounding or fee calculation rules changed.
- New IDs follow a format unsupported by old parsers.
- Data was normalized or encrypted under new rules.

The old binary may read records cleanly yet compute wrong results without crashing. This can be more dangerous than loud errors because bad data keeps getting written or propagates downstream.

Inspect not just schema but semantics, scope of updated records, proportion of new data, and read/write compatibility of the old version. When new data has become the canonical state, reverting to old code can corrupt business correctness.

## 5. Danger Case: New Messages Already Entered Queues or Event Stores

In asynchronous systems, producers and consumers may deploy independently. Once a new producer emits messages under a new schema, rolling back consumers to an old version can cause messages to be rejected or misprocessed.

Common scenarios:

- Messages added required fields or renamed fields.
- Producers emitted new enums unrecognized by old consumers.
- Event semantics changed despite an unchanged schema.
- New consumers already wrote data in a new format.
- Event replay may redeliver new messages hours or days later.
- Queues hold messages from both old and new versions in the same backlog.

Before rolling back consumers, determine which producers are emitting, which message versions remain in flight, where consumer groups sit, and whether replay can occur. You may need to keep the new consumer while fixing logic, revert the producer to a compatible format, or deploy an adapter reading both schemas.

Never purge a queue merely to let an old consumer start cleanly. Messages may represent valid transactions. If messages must be quarantined or transformed, plan for preservation, deduplication, and replay.

## 6. Danger Case: External Side Effects Already Occurred

Code rollback cannot recall an action already performed by another system.

Examples:
- Payment provider already captured funds.
- Emails or SMS already sent.
- Webhooks already triggered partner workflows.
- A shipment was already created.
- Messages already caused consumers to take action.
- Cloud resources were deleted or provisioned.
- Access permissions were granted or revoked.

When the old version runs again, it may reprocess the same transaction under old logic and trigger a duplicate side effect. For example, the old version does not recognize that a new payment attempt already captured funds, so it tries charging again.

Query authoritative external systems using transaction IDs or idempotency keys, classify outcomes as requested/accepted/completed/unknown, and execute compensation when needed. Never assume an image rollback reverses transactions or erases traces.

## 7. Danger Case: Old Version Contains a Patched Security Vulnerability

Rollback can re-expose a known vulnerability. If the new release includes security patches, certificate validation updates, authorization fixes, or dependency upgrades addressing CVEs, reverting to the old version reopens the attack surface.

Consider:

- Does the new release contain security patches or trust policy updates?
- Is the vulnerability actively exploited or has a public exploit?
- Can the old version be isolated enough to mitigate risk?
- Can you forward-fix on top of the patched codebase?
- Are old dependencies or base images still supported?
- Does rollback reinstate revoked credentials, endpoints, or permissions?

If the new release carries critical patches, prioritize fixing forward on the patched branch or deploying a compatible hotfix. Use the old version temporarily only after risk assessment, explicit containment, and a defined removal deadline.

Never equate "previous stable version" with "previous safe version." Security posture is part of rollback criteria.

## 8. Danger Case: Dependencies Were Upgraded Independently

A service may depend on shared databases, brokers, APIs, runtimes, protocols, or libraries. If a dependency upgraded and dropped support for the old version, rolling back the service can trigger compatibility failures.

Examples:

- Database deprecated an old authentication method.
- Upstream API removed old fields or endpoints.
- Broker switched protocols or schema policies.
- Runtime or base image lacks libraries required by the old binary.
- New TLS policies reject ciphers or certificates used by old clients.
- Shared libraries or service contracts changed.

Check dependency versions and compatibility matrices at rollback time. Do not inspect only the service manifest; verify live upstream/downstream states and active policies.

If dependencies cannot safely roll back, update the current service to remain compatible with the new dependency or deploy an adapter. Rolling back entire dependencies widens blast radius and adds downtime.

## 9. Danger Case: Rollout Created a Mixed-Version State

During rolling deployments, canaries, or blue-green cutovers, multiple versions may run simultaneously. If new instances processed requests or wrote data, rolling back only some replicas can yield untested version combinations.

Examples:
- New replicas write data in a new format while old replicas read the same table.
- New producers emit events while old consumers still run.
- New workers claim jobs with semantics different from old workers.
- Old and new cache keys coexist.
- Requests traverse multiple services running mismatched versions.

Inventory running instances and versions, determine which requests hit each version, and identify what data was created. Where systems require overlap compatibility, verify the running combinations.

Never scale down a candidate before checking for active jobs or in-flight messages. Draining, pausing consumers, or waiting for transactions to finish may be required before shifting traffic.

## 10. Danger Case: Configuration Rollback Breaks Current Operating Conditions

Configurations can change independently of artifacts. A release may have:
- Rotated secrets or certificates.
- Changed endpoints, DNS, or routing.
- Changed pool sizes, timeouts, or retry policies.
- Granted new permissions or revoked old ones.
- Enabled feature flags or shifted cohorts.
- Changed encryption keys or config formats.

Restoring a whole old config snapshot may cause the system to use revoked credentials, call retired endpoints, or reinstate disallowed permissions.

Classify configs by type and impact: directly rollbackable, requiring compatible conversion, or prohibited from restoration for security reasons. Use dedicated rotation workflows for secrets/certificates and verify consumers. For routing, inspect DNS TTLs, connection pools, and backend health. For feature flags, assess in-flight requests and started side effects.

## 11. Danger Case: Rollback Disrupts In-Progress Migrations or Jobs

A migration or background job may have partially completed. Rolling back the application or manifests while jobs remain active can leave the system inconsistent.

Examples:
- A backfill updated several partitions without finishing.
- Migration DDL committed before the ledger was recorded.
- New workers process messages against new checkpoints.
- Periodic jobs created records without updating final statuses.
- A cleanup task deleted temporary data still needed by the old version.

Before rolling back, check whether jobs are running, where checkpoints sit, which batches committed, whether locks/leases are held, and whether operations are resumable or idempotent. Never delete job or lock records just to unblock a pipeline step.

If state is unclear, hold the rollout, query authoritative data sources, and reconcile before making further changes.

## 12. When Rollback Can Increase Blast Radius

Rollback can turn a localized bug into a system-wide outage when:

- The candidate affected only one cohort, yet rollback sends all traffic to an incompatible old version.
- The old version lacks support for schemas or messages already created by the candidate.
- Rolling back one service breaks contracts expected by multiple downstream consumers.
- Simultaneously rolling back multiple services creates untested version combinations.
- Reverting configs severs connections to transitioned dependencies.
- Rollback reopens security vulnerabilities or revoked credentials.

Compare the blast radius of all options: keeping the candidate while disabling a feature, partially shifting traffic, rolling back a single service, forward-fixing, or recovering data. Choose the action that limits impact while preserving system-wide compatibility.

## 13. Decision Matrix: Rollback or Forward-Fix?

The table below provides a reference framework. Actual decisions must rest on evidence of system state.

| Condition | Rollback Likely Appropriate When | Forward-Fix Usually Safer When |
|---|---|---|
| Schema | Schema stays compatible with old version | Breaking migrations already applied |
| Data | New data safely read/written by old version | Data semantics or format changed |
| Messages | Queue holds no new messages or old version reads them | New messages emitted that old consumers cannot parse |
| Side effects | None occurred or already reconciled | Side effects ongoing or uncertain |
| Security | Old version does not reopen critical flaws | New version includes critical security fixes |
| Dependencies | Upstream/downstream still support old version | Dependencies transitioned irreversibly |
| Mixed versions | Old/new combinations tested | Rollback combinations untested |
| Recovery time | Rollback is fast and rehearsed | Rollback needs risky reverse migrations or restores |
| Root cause | Bug isolated to candidate; old version safe | Bug lies in shared data, config, or dependencies |

Intermediate options exist: disable a feature flag, halt canary expansion, shift traffic for one cohort, keep consumers compatible, or deploy an adapter. Avoid forcing a binary choice between rolling everything back or keeping everything as is.

## 14. Pre-Rollback Assessment Workflow

Before running a production rollback, step through:

1. **Define objective:** which error must stop, which impact must shrink, and what minimum service must stay up?
2. **Freeze expansion:** halt promotion or traffic increases during assessment.
3. **Identify current state:** artifact digests, config revisions, schema versions, queues, and active operations.
4. **Map mixed-version scope:** which services, workers, regions, tenants, and cohorts run which versions.
5. **Check compatibility:** old binary against current schema, data, messages, configs, and dependencies.
6. **Check security:** confirm old version does not drop patches or restore unsafe permissions/credentials.
7. **Assess side effects:** inspect transactions, webhooks, messages, and external operations.
8. **Estimate blast radius:** compare rollback, feature disable, traffic shift, and forward-fix.
9. **Select approach and owner:** record decision-maker, action, stop conditions, and success criteria.
10. **Execute step by step:** modify one layer under control, observe, and verify before proceeding.

If compatibility evidence is missing, never assume rollback is safe. Hold state, restrict traffic, or disable faulty behavior while investigating.

## 15. When Forward-Fix Is the Safer Choice

Forward-fix deploys a new bug-fix version built atop current system state. It is typically suitable when the system has transitioned to a state the old binary cannot understand or safely revert from.

Cases favoring forward-fix:

- Schemas already contracted or data moved to a new format.
- Producers already emitted new messages old consumers cannot handle.
- The new version carries security patches that must remain.
- Dependencies upgraded irreversibly.
- Side effects occurred requiring new code to reconcile or compensate.
- Rollback produces incompatible mixed-version topologies.
- Reverse migrations risk data loss or prolonged locks.

A forward-fix should have minimal scope, addressing the identified cause while preserving needed compatibility changes. Keep unrelated refactors or features out of hotfixes. Build new artifacts from trusted sources, run targeted tests, and promote via canary if conditions permit.

## 16. Separating Impact Mitigation from Root-Cause Fixing

During an incident, two parallel tracks may be needed:

**Immediate impact mitigation:** disable feature flags, stop consumers, pause jobs, shift traffic, rate-limit tenants, or block an endpoint.

**Root-cause fixing:** fix code, migrations, contracts, configs, or dependencies, then build and deploy the fix.

Separating these tracks keeps teams from doing a full rollback merely to stop one buggy behavior. Verify that mitigation actually works: new requests no longer hit the faulty branch, in-flight work is handled, and unwanted side effects cease.

Do not rely on feature flags if the bug hits startup, authentication, or foundational components flags cannot govern. In those cases, shift traffic or swap artifacts per recovery plans.

## 17. Example: Orders API After Schema and Data Changed

Suppose a new Orders API version changed how fulfillment status is stored. A migration added new fields, backfill updated most orders, and the candidate wrote several new statuses. Later, a bug causes orders in `PARTIALLY_FULFILLED` to be miscalculated in reports.

Rolling back immediately to the old binary:
- Old code does not recognize the new status.
- Some queries skip or misinterpret records.
- Old workers may replay events under old semantics.
- Reports generate wrong totals or overwrite new statuses.

A safer approach:

1. Halt release expansion and disable the new reporting branch if possible.
2. Identify backfilled records, traffic-updated records, and emitted events.
3. Test the old binary against the current schema and representative new values.
4. If incompatible, keep the current schema and data.
5. Fix the reporting logic in a small forward-fix that understands both old and new statuses.
6. Run contract tests, reconciliation queries, and a scoped canary on a limited cohort.
7. Expand only once report figures match the authoritative data source.

Here, code rollback would corrupt business data widely; forward-fixing the reader while preserving data state is safer.

## 18. Example: New Version Patches Security Yet Regresses Performance

Suppose a release updates a TLS library to fix a vulnerability, but some older clients see higher handshake latency. Rolling back to the prior image lowers latency yet reintroduces the exploitable library.

Handling considerations:

1. Assess severity and exploitability of the patched vulnerability.
2. Keep the security patch in the serving artifact.
3. Categorize affected clients by version and cipher/protocol.
4. Find compatible configurations or update clients without weakening trust policies.
5. Create a hotfix atop the patched dependency and verify handshakes, latency, and security policy.
6. Deploy as a canary, monitoring both security signals and performance.
7. Consider temporary fallback only with security-owner-approved containment and an explicit deadline.

This shows performance metrics cannot be the sole rollback trigger. Security posture and old-version risk must factor into the decision.

## 19. Executing Controlled Rollback Once Confirmed Safe

If assessment confirms rollback is appropriate, run through a sequence that can stop at each checkpoint:

1. Record current release, target revision, and rollback reason.
2. Stop promotion and lock pipelines that might overwrite changes.
3. Confirm old artifact, digest, and provenance remain trustworthy.
4. Confirm schema, data, messages, config, and dependencies are compatible.
5. Drain or handle in-flight requests/jobs per policy.
6. Shift traffic or deploy the old artifact within defined scope.
7. Monitor readiness, error rates, latency, and business metrics.
8. Check side effects and reconcile data.
9. Confirm related components sit at supported version combinations.
10. Save the recovery record and next steps.

Do not roll back all services simultaneously if the dependency graph demands ordering. You may need to revert producers first while holding new consumers, or roll back one service only after a compatibility adapter is ready.

If any checkpoint reveals bad data, rising errors, or dependency incompatibilities, halt the sequence and fall back to a verified recovery state.

## 20. Designing Releases So Rollback Always Has a Safe Retreat

Recoverability must be designed pre-deploy. Helpful practices include:

- Use expand-and-contract for schemas.
- Preserve API and message compatibility across version overlap windows.
- Place feature flags at boundaries of critical side effects.
- Pin artifacts by digest and retain trusted builds.
- Store config revisions, migration versions, and release metadata.
- Test rollback against data created by the candidate.
- Test old consumers against new messages if that combination can occur.
- Use idempotency and reconciliation for side effects.
- Maintain runbooks for stopping traffic, draining workers, and recovering.
- Identify security patches or dependencies prohibited from rollback.
- Rehearse forward-fix and restore in production-like environments.

A strong release gate asks not only "can the candidate deploy?" but also "if the candidate fails after writing data, how do we recover?". Without an answer, shrink release scope or add compatibility before expanding.

## 21. Recording Decisions and Evidence

Recovery records should document why rollback was chosen or ruled out:

- Incident ID, release ID, and detection timestamp.
- Current artifact digest, version, and config revision.
- Target revision evaluated.
- Schema/migration version and types of altered data.
- Message schemas, queue backlogs, and consumer versions.
- Dependency and security posture.
- Side effects occurred, in flight, or unknown.
- Options evaluated: rollback, disable, traffic shift, forward-fix, restore.
- Blast radius and rationale for chosen option.
- Owner, approver, and checkpoints.
- Smoke test, business verification, and reconciliation results.
- Remaining impact and follow-up actions.

Never store secrets, tokens, or unnecessary personal data in records. Use transaction IDs and references to access-controlled systems.

## 22. Checklist: When Might an Old Version Make Things Worse?

Before rolling back, confirm:

- [ ] Current schema remains compatible with the old binary.
- [ ] Written data contains no formats or semantics misinterpreted by the old version.
- [ ] Running migrations, backfills, and jobs have known statuses.
- [ ] New messages in queues/event stores are safely processed by old consumers.
- [ ] External side effects have been queried and reconciled.
- [ ] Old version does not reopen removed security flaws or trust policies.
- [ ] Dependencies, protocols, databases, and runtimes still support the old version.
- [ ] Mixed-version topology and rollback ordering have been assessed.
- [ ] Current secrets, certificates, keys, and configs remain compatible with the old version.
- [ ] Old artifact has a trusted digest and provenance.
- [ ] Blast radius of rollback is lower or more controllable than alternatives.
- [ ] Plans exist to stop, drain, shift traffic, and recover at each checkpoint.
- [ ] Forward-fix or feature disable has been evaluated.
- [ ] Post-action health checks, smoke tests, business verification, and reconciliation are planned.
- [ ] Decision and evidence are logged in the recovery record.

Rollback is safe only when the old version remains compatible with current data, contracts, dependencies, and security posture. If a release changed schemas, data semantics, messages, or side effects, reverting to an old binary can create new failures or widen blast radius. In such cases, retain the transitioned state, contain faulty behavior, and release a controlled forward-fix. Designing compatibility and testing recovery upfront helps teams choose the right response during incidents rather than defaulting to the previous version.
