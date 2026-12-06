# Coordination and Governance

## Tracing who deployed what, where, when, and with what outcome

A deployment is more than a single command succeeding. It is a chain of events spanning the requester, pipeline, approval system, registry, controller, cluster, load balancer, and post-release verification steps. During an incident or audit, a team must be able to answer: who initiated the change, who approved it, which artifact was deployed, which configuration was applied, where the target was, when each step happened, and what the actual outcome was.

**Deployment traceability** is the ability to link those events and pieces of evidence into an auditable history. It supports incident investigation, blast radius determination, proof of change controls, environment comparisons, and accurate rollbacks when needed.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, deployment traceability connects CI/CD, artifacts, approvals, target environments, rollouts, and post-deployment verification. A sound record does not just state "deploy succeeded"; it identifies actors, subjects, scope, timestamps, decisions, and observed post-action state.

### 1. Five questions a deployment record must answer

A deployment record can be structured around five questions:

1. **Who?** Who requested, triggered, approved, executed, or automated the operation?
2. **What was deployed?** Which artifacts, source revisions, manifests, configurations, migrations, and feature flags were involved?
3. **Where?** Which service, environment, cluster, namespace, region, zone, tenant, or traffic cohort was affected?
4. **When?** When were requests, approvals, starts, completions, traffic shifts, and verifications executed?
5. **What was the outcome?** Was the command accepted, did workloads converge, did traffic shift, did verification pass, or were there failures/exceptions?

These questions must be answered with linkable data rather than free-form prose alone. For example, a person's name in a log line does not prove identity; an image tag does not uniquely identify an artifact if tags are mutable; a green pipeline does not prove production is running the intended version.

### 2. Deployment records, audit logs, and release records

These three record types are related but serve distinct roles:

| Record | Purpose | Typical contents |
|---|---|---|
| Release record | Describes a version or release prepared for delivery | Release ID, service, artifact digest, source revision, change summary |
| Deployment record | Captures a single application of a release to a specific target | Deployment ID, target, actors, timestamps, rollout state, and verification |
| Audit log | Captures control-relevant actions and decisions | Who changed, approved, accessed, rejected, or executed which operation |

A single release may be deployed multiple times across multiple environments or regions. Therefore, a release ID must never replace a deployment ID. Audit logs can record multiple events across a deployment's lifecycle: creation, approval, start, retries, pauses, promotions, rollbacks, and closure.

Do not overwrite a single summary record across every step. Retaining chronological events preserves history and reveals how states evolved.

### 3. Distinguishing requester, approver, and execution identity

A deployment involves multiple actors with distinct responsibilities:

- **Requester/initiator:** person or system creating the release request.
- **Approver:** person authorized to approve the change or exception.
- **Executor:** pipeline, deployment controller, or service identity carrying out the operation.
- **Operator:** human manually intervening, pausing, resuming, or handling incidents.
- **Verifier:** human or automation confirming post-deployment outcomes.

Do not collapse everyone into one `username` field. The person clicking run on a pipeline may differ from the identity the cluster sees on API calls. A controller may reconcile independently long after a user ended their session. Records must retain both initiating actors and execution identities.

For automation, record service account/workload identity names, issuers, subjects, or principal IDs as supported by the platform. For humans, prefer immutable user IDs or identity provider subjects over mutable display names. When impersonation or role assumption occurs, log both the original principal and the assumed principal.

### 4. Recording who approved and what they approved

Approvals are meaningful only when tied to the exact change and scope. An approval record should capture:

- Approval ID and decision status.
- Approver identity ID and role at approval time.
- Approved release ID, deployment request, or change record.
- Artifact digest and source revision.
- Environment, region, and rollout scope.
- Policy version and evaluated gates.
- Request timestamp, decision timestamp, and expiration window.
- Rejection rationale, waivers, or attached conditions, if any.

If the artifact, configuration, migration, or target scope changes post-approval, determine whether the approval stays valid or requires re-approval. Never reuse an approval simply because a branch name or release label stays the same.

For high-risk changes, separation of duties may require an approver independent of the release creator. Systems must store that relationship for subsequent auditing.

### 5. Identifying exactly "what was deployed"

Version labels or image tags rarely suffice to identify actual content. A deployment record should link immutable or verifiable identifiers:

- Source repository and commit/revision.
- Build run ID and pipeline definition version.
- Artifact/package/container image digest.
- Provenance/attestation and signatures if required.
- Corresponding SBOM or dependency inventory.
- Manifest, chart, bundle, or deployment package version.
- Config version/checksum and feature flag snapshot.
- Database migration ID/version.
- Policy version used to evaluate the release.

For containers, digests pinpoint the exact deployed image contents. Tags like `latest`, `stable`, or `2.4.0` can be overwritten or repointed if the registry lacks immutability enforcement. For package managers, record checksums or equivalent artifact identifiers.

Never store full sensitive configurations in audit records. Record config revisions, safe checksums, or references to protected snapshots; never write plaintext passwords, tokens, private keys, or secrets into logs.

### 6. Identifying "where it was deployed"

An environment name like `production` may be insufficient. Systems spanning multiple clusters, regions, namespaces, or tenants must record explicit targets:

- Service/application and component.
- Environment: development, test, staging, production, or internal name.
- Cloud account/project/subscription or data center.
- Region and availability zone, if applicable.
- Cluster, namespace, node pool, or deployment group.
- Workload/resource name and revision.
- Tenant, cohort, route, or traffic share if scoped.

Scope must mirror reality. If a release deploys to three regions and only two finish, do not mark a single global `production` status as success. Maintain per-target deployment records for each independently succeeding or failing unit, then aggregate at the release level.

### 7. Recording timestamps under a consistent convention

A deployment spans multiple milestones:

- Request created.
- Approval requested and approved/rejected.
- Pipeline queued and started.
- Artifact fetched and deployment applied.
- Workload rollout started and completed.
- Traffic shifted or promotion occurred.
- Verification started and completed.
- Deployment closed or rollback initiated/completed.

Store timestamps in standardized UTC alongside precision and source metadata where needed. UIs can render local user time zones, while raw records must obey one consistent convention to correlate across pipelines, clusters, and audit systems.

Clocks across hosts can drift. NTP or time synchronization reduces skew, yet timestamps across systems should never be assumed perfectly aligned. For investigations requiring strict event ordering, store event sequence numbers, operation IDs, or authoritative clock sources; distinguish event time (when it occurred) from ingest time (when the log was received).

### 8. Recording outcomes per stage

Deployment states should clearly communicate degree of completion:

| State | Meaning |
|---|---|
| REQUESTED | Request created |
| PENDING_APPROVAL | Waiting for approval |
| REJECTED | Request denied |
| QUEUED | Waiting for executor |
| RUNNING | Operation actively running |
| APPLIED | Control plane accepted config/change |
| ROLLING_OUT | Workloads replacing or converging |
| PAUSED | Paused awaiting condition or investigation |
| VERIFYING | Post-deployment checks running |
| SUCCEEDED | Mandatory conditions passed |
| FAILED | A mandatory step failed |
| ROLLED_BACK | Rollback executed; store verification results separately |
| UNKNOWN | Insufficient evidence to conclude |

State names vary by tool, but semantics must stay unambiguous. `APPLIED` does not equal `SUCCEEDED`; `ROLLED_BACK` does not prove service recovery. When an operation times out or loses connectivity, mark `UNKNOWN` until actual state is re-read.

Record individual gate outcomes, errors, warnings, retry counts, wait times, and next actions. An aggregate state aids dashboards, yet must never discard granular events.

### 9. Deployment event model

Events should share a standard envelope so disparate systems can exchange and query them:

~~~yaml
eventId: evt-01J2ABCDEF
eventType: deployment.rollout.completed
schemaVersion: 1
eventTime: "2026-12-02T09:15:30Z"
ingestedAt: "2026-12-02T09:15:31Z"
correlationId: release-2026-12-02-014
causationId: evt-01J2ABCDE0
actor:
  type: service
  id: deploy-controller-production
  initiatedBy: user-1842
action:
  verb: rollout
  result: succeeded
subject:
  service: orders-api
  releaseId: release-2026-12-02-014
  artifactDigest: "sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
target:
  environment: production
  region: region-a
  cluster: cluster-prod-a
  namespace: commerce
  workload: orders-api
outcome:
  desiredRevision: "deployment-revision-42"
  actualRevision: "deployment-revision-42"
  readyReplicas: 6
  desiredReplicas: 6
  verification: passed
~~~

This schema is illustrative, not a mandatory platform standard. Identifier values must come from real systems; never use placeholder examples as production data. Fields should be standardized and versioned so consumers handle schema evolution cleanly.

### 10. Linking events with IDs

One release can spawn multiple pipeline runs, deployment requests, approvals, and target operations. Relying solely on timestamps or service names makes joining events error-prone.

Use distinct IDs:

- **Release ID:** identifies the logical release.
- **Build ID:** identifies a single artifact build.
- **Artifact digest:** identifies artifact contents.
- **Deployment ID:** identifies a single deployment execution.
- **Target operation ID:** identifies an operation in one cluster/region.
- **Approval ID:** identifies an approval decision.
- **Incident ID:** links a deployment to an incident, if any.
- **Correlation ID:** joins events belonging to the same flow.
- **Causation ID:** points to the event that directly triggered the current event.

Do not overload one ID across all concepts. A release can deploy multiple times; one deployment can span multiple targets; one target operation can retry. Preserving parent/child and causal links enables accurate investigation.

### 11. Deployment traces in CI/CD pipelines

Pipelines should emit events at meaningful checkpoints, not only when the final job exits:

1. Source revision selected and build started.
2. Artifact built, signed, or attested.
3. Tests, scans, and policy gates completed.
4. Release record created.
5. Approval requested and decided.
6. Deployment request sent to target.
7. Controller begins reconcile/rollout.
8. Workloads and traffic reach desired state.
9. Post-deployment verification runs.
10. Release marked succeeded, failed, paused, or rolled back.

Each step should emit an event or append to a versioned history record. Do not rely purely on unstructured console logs, which truncate, expire, or lack queryable fields.

### 12. GitOps and reconciliation traces

Under GitOps, a user merges a commit and a controller reconciles asynchronously afterward. The person merging is not necessarily the executor calling the API; the controller is the executor. A complete record links:

- Git repository, commit SHA, and pull request/change reference.
- Author and reviewer/merger identities.
- GitOps application/source revision.
- Controller identity and reconcile operation.
- Managed cluster, namespace, and resources.
- Sync outcome, health assessment, and drift status.
- Timestamps when the controller observed the commit and completed reconciliation.

One commit may reconcile multiple times. Not every reconciliation is a new release; it may simply be drift remediation or retry after transient errors. Separate release events from reconciliation events to avoid skewing release counts.

If emergency edits occur directly on a cluster, audit logs must capture the actor, command/API action, modified resources, and rationale. Follow up by linking a commit updating desired state so manual changes are never lost.

### 13. Capturing artifact provenance and supply chain evidence

To know where an artifact originated and whether it is trustworthy, link deployment records to supply chain evidence:

- Source repository and commit.
- Build system, pipeline identity, and builder version.
- Dependency lockfile or SBOM.
- Non-sensitive build parameters.
- Provenance/attestation.
- Signatures and signer identity.
- Registry artifact digest.
- Vulnerability/policy scan outcomes.

Provenance verifies which workflow built the artifact and from which source. Signatures verify artifacts or attestations came from trusted signers. Recording only a build pipeline name is insufficient without proving the deployed artifact's contents match the tested artifact.

Never store private signing keys or registry credentials in records. Store only key IDs, signer identities, verification outcomes, and references to protected evidence.

### 14. Capturing configuration without exposing secrets

Two deployments using the same artifact can behave differently if configurations differ. Therefore, capture:

- Config repository and revision.
- Manifest/chart/Kustomize bundle version.
- Config checksum or snapshot ID.
- Feature flag version and targeting scope.
- Secret reference/version ID if supported by the provider.
- Policy version and admission decision.
- Non-sensitive parameter values impacting rollout.

Never place secret values, tokens, private keys, or credentials inside audit events. For secrets, record references, version identifiers, or resolution status; access to secret values stays confined to the secret manager. If config snapshots hold sensitive fields, store them in access-controlled storage and link only their URI/ID in deployment records.

When comparing before/after configs, use redacted diffs. A checksum reveals that content changed, though it cannot replace proper access controls and auditing on the underlying snapshot.

### 15. Approvals, policy gates, and waivers require evidence

When a pipeline pauses at an approval gate, record:

- Which gate was evaluated and which policy version applied.
- Which conditions scored PASS, FAIL, or UNKNOWN.
- Which evidence was evaluated: test reports, scans, metrics, change records.
- Who was requested to approve and who decided.
- Whether the decision bound to the right artifact/target.
- Whether approval expired or invalidated when inputs changed.

For waivers, record the waived condition, rationale, residual risk, compensating controls, owner, approver, and expiration date. Never record a waiver as a normal PASS. When policy versions evolve, preserve the exact version applied to historical decisions so past reasoning remains reconstructible.

### 16. Deployment records for multi-target rollouts

A release targeting multiple regions or clusters can end with mixed outcomes—for example, region A succeeds, region B is still rolling out, and region C stalls due to capacity.

Do not record only a single global `SUCCEEDED`/`FAILED` state. Record per-target state alongside the aggregate:

| Target | Artifact | State | Verification |
|---|---|---|---|
| production/region-a | digest X | SUCCEEDED | PASS |
| production/region-b | digest X | ROLLING_OUT | PENDING |
| production/region-c | digest X | PAUSED | UNKNOWN |

The overall release may stay `PARTIAL` or `IN_PROGRESS` until all mandatory targets pass or a halt decision is made. Dashboards should make clear which targets are serving new traffic, which are not, and whether partial rollback is warranted.

### 17. Recording retries, pauses, resumes, and rollbacks

A deployment may retry due to network timeouts or transient controller unavailability. Retries must link to the original operation without erasing prior failures.

Events to capture:

- Attempt number and operation ID.
- Retry reason and failure category.
- Whether the operation is idempotent.
- Pause/resume timestamps and initiating actor or policy.
- Which gate placed the rollout on hold.
- Whether artifact/config/target changed between attempts.
- Rollback target revision and verification outcome.

If an operation times out, never assume nothing happened. Read actual state and operation status before retrying. Use idempotency keys or deduplication when APIs support them.

Record rollbacks as new operations linked to the failed deployment rather than overwriting failed deployment history. Rollback records must include restored artifact/config, actor, rationale, target, and post-rollback verification.

### 18. Audit logs must be tamper-resistant

Deployment traces are trustworthy only if individuals with deploy permissions cannot alter or delete history to hide actions. Depending on requirements, apply:

- Centralized logging external to the target deployment cluster.
- Append-only or write-once permissions on event stores.
- Storage immutability/object locks aligned with retention policies.
- Cryptographic signatures or hash chains to detect tampering.
- Separation between deploy privileges and audit storage administration.
- Auditing of reads and exports on the log store itself.
- Independent backups and retrieval testing.

Not every system needs a blockchain or exotic architecture. Protections should match the threat model, audit standards, and retention window. What matters is controlling who can create, read, edit, delete, and alter retention rules on evidence.

### 19. Retention, access, and data protection in audits

Deployment records may contain user IDs, IPs, repository paths, topologies, vulnerability findings, and sensitive operational metadata. Apply:

- Retention schedules by data class and legal/audit requirements.
- RBAC governing viewing, exporting, and administering logs.
- Encryption at rest and in transit.
- Auditing reads or exports of sensitive records.
- Redaction of secrets and unnecessary personal data.
- Data partitioning by organization, tenant, or environment as needed.
- Legal hold or evidence preservation workflows during incidents.

Do not retain data indefinitely without justification. Conversely, never purge critical logs before investigation or audit windows close. Retention policies must be explicitly governed as part of the platform.

### 20. Correlating with metrics, logs, and traces

Deployment IDs and release IDs should appear in telemetry to tie changes to runtime behavior:

- Logs include release ID, service version, environment, and trace ID.
- Metrics carry appropriate release/version/region labels.
- Trace spans include service version and deployment metadata.
- Dashboards show markers at rollout start, traffic shifts, and rollbacks.
- Alerts link directly to the active release on the affected target.

Avoid high-cardinality labels like request ID or user ID in metrics. Use traces/logs for per-request detail and metrics for aggregation. Keep secrets and sensitive payloads out of telemetry.

Well-designed dashboards allow comparing stable vs. canary over identical windows, routes, and cohorts. During incidents, operators can pivot straight from an alert to traces, deployment records, and related commits without hunting across disconnected tools.

### 21. Using deployment traces for incident investigation

When an incident hits, deployment history narrows the search space:

1. Pinpoint when errors started and which services/regions/tenants are affected.
2. Locate deployments and config changes occurring before or during that window.
3. Compare artifact digests, source revisions, and config versions between healthy and affected targets.
4. Check who requested, who approved, and which identity executed.
5. Inspect tests, scans, policies, and approval evidence from release time.
6. Overlay rollout/traffic timelines against metrics, logs, and traces.
7. Identify which targets received the release and which did not.
8. Check migrations, secret rotations, feature flags, and dependency changes.
9. Link rollback/roll-forward decisions with post-action outcomes.
10. Document evidence, impact scope, and preventive actions.

Time correlation does not prove causation. A deployment right before an incident is a prime suspect, yet diffs, telemetry, and concurrent events like dependency outages or network incidents must also be checked.

### 22. Querying deployment history

A traceability system must support multi-dimensional queries:

- Service and environment.
- Release ID or deployment ID.
- Artifact digest or source commit.
- Requester, approver, and executor identity.
- Time range.
- Region, cluster, namespace, or tenant.
- Status and operation type.
- Linked incident/change tickets.

Example operational queries:

- Which production deployments were executed by a given service identity in the past 24 hours?
- Which clusters currently run artifact digest X?
- Which releases were approved but not yet deployed to every region?
- Which deployments modified config versions during the incident window?
- Who waived a policy gate and when does that waiver expire?
- Are any `FAILED` deployments still receiving traffic on the broken revision?

Queries should return records linking back to raw evidence while enforcing access controls on sensitive fields.

### 23. Example: tracing an orders-api release from commit to production

Suppose a team ships `orders-api` release 10.4.0.

**Source and build:** a commit SHA merges via a reviewed pull request. The CI run produces image digest X, an SBOM, and provenance. Unit, integration, contract tests, and security scans tie to the build ID.

**Release:** the system creates release ID `R-104` recording the service, digest X, source revision, config revision, migration version, and change summary.

**Approval:** the release manager approves the production target. The approval record stores identity ID, role, policy version, digest X, permitted regions, and expiration window.

**Execution:** the deployment controller, acting under a service identity, deploys digest X to production cluster region A. The deployment record captures initiator, executor, operation ID, namespace, workload revision, and timestamps.

**Rollout:** three new replicas become Ready sequentially. The controller logs rollout progress events; the traffic manager shifts 10%, then 50%, then 100% per gates.

**Verification:** smoke tests and synthetic transactions pass. Error rate, p95 latency, and order success remain within guardrails through the stability window. The final record links test outcomes, metric windows, and actual digest.

**Hypothetical investigation:** if order success drops in region A hours later, the team queries release `R-104`, compares digests/configs against region B, inspects the traffic-shift timeline, and checks dependency changes. They can immediately pinpoint affected targets and review the exact evidence used to promote.

This example demonstrates why release records, deployment records, approvals, and runtime telemetry must link together. Without shared IDs or immutable digests, investigations drag out and risk blaming the wrong change.

### 24. Common mistakes

**Logging only the person who clicked deploy.** Pipelines or controllers are the identities executing API calls. Record both initiator and executor.

**Recording only image tags.** Tags can be overwritten. Record immutable digests or checksums.

**Using one release ID for every deployment.** A release can target multiple environments and deploy multiple times. Use distinct deployment/operation IDs.

**Storing only final state.** Hides executed steps, retries, or who paused rollouts. Retain chronological events.

**Equating green pipelines with production success.** Pipelines often finish before traffic shifts and business verification complete. Capture actual rollout and post-deployment verification outcomes.

**Omitting granular targets.** Generic `production` masks failing regions or clusters. Maintain per-target records.

**Failing to bind approvals to artifacts.** Approvers may have signed off on a different digest. Bind approvals to release snapshots and targets.

**Writing secrets into audit logs.** Logs are widely accessed and long-lived. Record only secret references/versions or check status.

**Allowing deployers to edit logs.** Anyone able to alter both systems and evidence can hide actions. Separate permissions and use tamper-resistant storage.

**Unsynchronized clocks.** Timestamps across pipelines, clusters, and telemetry drift. Standardize on UTC, sync clocks, and preserve event/operation IDs.

**Conflating reconciles with releases.** Controllers reconcile repeatedly for one commit. Distinguish reconciliation events from deployment/release events.

**Omitting manual changes.** Direct cluster hotfixes lose change lineage without audit logs and follow-up commits updating desired state.

### 25. Deployment traceability implementation checklist

Before trusting a deployment traceability setup, teams should confirm:

- [ ] Release IDs, deployment IDs, operation IDs, and correlation IDs serve distinct roles.
- [ ] Records answer who requested, approved, executed, and verified.
- [ ] Human identities and service/workload identities are separated.
- [ ] Artifacts use immutable digests/checksums.
- [ ] Source revisions, build runs, provenance, SBOMs, and scan results are linked.
- [ ] Config, manifest, migration, and feature flag versions are safely logged.
- [ ] Secrets are referenced only; zero plaintext appears in records or logs.
- [ ] Targets capture environment, service, region, cluster, namespace, and rollout scope.
- [ ] Timestamps use UTC and distinguish event time from ingest time.
- [ ] Chronological history tracks stages, retries, pauses, resumes, promotions, and rollbacks.
- [ ] Outcomes separate apply, rollout, traffic, and post-deployment verification.
- [ ] Multi-target deployments track per-target statuses.
- [ ] Approvals bind to artifact/target/policy version and carry expirations.
- [ ] Waivers include rationale, owner, scope, mitigations, and expiry.
- [ ] GitOps reconcile events are separated from release events.
- [ ] Audit logs are centralized, access-controlled, and protected against tampering.
- [ ] Retention, encryption, redaction, and access auditing are defined.
- [ ] Deployment/release IDs correlate with metrics, logs, traces, and incidents.
- [ ] Queries locate deployments by service, actor, digest, target, timeframe, and status.
- [ ] Procedures cover operation timeouts and `UNKNOWN` states.

### 26. Deployment investigation checklist

- [ ] Identify the incident window and affected targets.
- [ ] Locate matching release/deployment/operation IDs.
- [ ] Verify actual artifact digest and source revision.
- [ ] Identify initiator, approver, executor, and operator.
- [ ] Inspect approvals, policy gates, waivers, and test evidence.
- [ ] Reconstruct timeline from request through rollout, traffic shifts, and verification.
- [ ] Compare configs, secret references, migrations, and feature flag versions.
- [ ] Confirm which regions/clusters/replicas received the release.
- [ ] Correlate logs, metrics, traces, and alerts via release ID.
- [ ] Document rollback/roll-forward actions and post-action outcomes.
- [ ] Preserve evidence, identify gaps, and assign follow-up owners.

### Conclusion

Deployment traceability turns each release into an auditable history: who initiated it, who approved it, which identity executed it, which artifact and config ran, which targets changed, when each milestone happened, and what actually resulted. Reliable traceability requires immutable artifact identifiers, separate release/deployment/operation IDs, per-target records, chronological events, and tight linkage to approvals and telemetry. Audit logs must be access-controlled, tamper-resistant, and free of plaintext secrets. When this data connects cleanly from commit to runtime and incidents, teams investigate faster, justify decisions, and determine the exact blast radius of every change.
