# Distinguishing Planning Documentation from Verified Results

An operational dossier may contain deployment plans, intended architectures, checklists, meeting minutes, and many statuses marked "completed." However, those documents do not by themselves prove that the system was deployed correctly, that tests ran, that backups can be restored, that alerts reach the right person, or that the on-call team can recover the service. If reviewers treat intentions and commitments as results, decisions to move a service into production may rest on unverified assumptions.

**Distinguishing planning documentation from verified results** means clearly identifying whether a document describes intended actions, desired configuration, executed actions, or results observed and confirmed with evidence. Every readiness conclusion must link to acceptance criteria, an evidence source, scope, timestamp, version, executor, and an appropriate reviewer.

In the DevOps Reliability Operations module, records and evidence form the foundation for evaluating ownership, SLIs/SLOs, capacity, security, backup/restore, monitoring, incident response, and Operational Readiness Reviews (ORR). Plans describe how the team intends to operate; evidence shows how a control actually performed under specific conditions. The ORR must inspect both types of documentation, but it may conclude "verified" only when traceable, properly scoped, and current results exist.

## 1. Distinguishing Intent, Execution, Result, and Acceptance

A document often moves through several states. Without explicit labels, a statement like "backup is ready" could mean a backup plan was written, a job was configured, or a restore ran successfully.

### Four Types of Information

- **Planned / Intended:** what is planned or committed to be done. Example: "The service will run two replicas across two availability zones."
- **Configured / Implemented:** configuration or change that has been created. Example: the manifest declares two replicas and topology spread rules.
- **Observed / Executed:** an action that ran or a state that was observed. Example: deployment rollout created both replicas across two zones.
- **Verified / Accepted:** results reconciled against criteria, evidence, and reviewed or accepted by an authorized party. Example: testing confirms one zone fails yet the service still meets its defined SLO.

These states do not automatically imply one another. Existing configuration does not prove runtime applied it; a running job does not prove data is restorable; a passing test in staging does not prove production was verified.

### Same Topic Across States

| Topic | Plan | Configuration/Implementation | Observed Result | Verification Evidence |
|---|---|---|---|---|
| Backup | "Daily backups" | Schedule and policy created | Job ran at 02:00 | Backup artifact, integrity result, and restore test |
| Alert | "P1 pages on-call" | Alert rule and route configured | Test alert fired | Delivery record to active rotation and acknowledgement |
| Capacity | "Handles 2,000 request/s" | Replicas/quotas declared | Load test generated 2,000 request/s | Test report with latency, error rate, saturation, and workload profile |
| DR | "RTO under 60 minutes" | Warm standby provisioned | Failover exercise completed | Timeline measuring RTO, recovery point, and business validation |
| Security | "Only signed images allowed" | Admission policy enabled | Test deployment rejected on invalid signature | Policy test record and audit event |
| Ownership | "Team A owns the service" | Service catalog lists Team A | Alerts route to the team | On-call delivery test, owner acknowledgement, and escalation record |

### Using Precise Verbs

Documentation should use wording that accurately reflects state:

- "Planned", "proposed", "target", "will" for plans.
- "Declared", "configured", "merged" for implementation.
- "Executed", "observed", "recorded" for execution.
- "Reconciled", "met criteria", "verified" for verification.
- "Exception accepted" for authorized risk acceptance.

Avoid writing "completed" without stating which step finished and where the evidence lives.

## 2. Identifying the Claim to Prove

Evidence is meaningful only when attached to a specific claim. A large log file or dashboard screenshot does not state on its own what has been proven.

### Claims and Evidence

- **Claim:** what the author wants the reader to believe is true.
- **Acceptance criterion:** testable condition determining whether the claim passes or fails.
- **Evidence:** data, artifacts, records, or observed results supporting the claim.
- **Verification method:** how reviewers inspect evidence against the criterion.
- **Scope:** service, environment, region, workload, version, and effective time.
- **Reviewer:** person responsible for evaluating the result.
- **Decision:** pass, fail, accepted with exception, or not assessed.

Example:

- Claim: "Production backups can recover the database within a 2-hour RTO."
- Criterion: "Restore from a production-like backup completes within at most 120 minutes; database opens; integrity checks pass; application smoke test succeeds."
- Evidence: "Restore exercise record, backup ID, database version, start/end timestamps, integrity report, and smoke-test result."
- Verification: "Reviewer reconciles timing, recovery point, and test output against the criterion."
- Decision: "Pass" or "Fail" with rationale.

The more critical the claim, the more concrete the criterion must be. "Has good monitoring" is too vague. "Alert for p99 latency breach is delivered to primary on-call within 5 minutes and acknowledged within 10 minutes during test" is testable.

### A Claim May Require Multiple Evidence Items

To prove a service is recoverable, one dashboard screenshot is not enough. You may need:
- Backup policy and backup job record.
- Artifact ID and backup timestamp.
- Restore execution record.
- Integrity/reconciliation result.
- RTO/RPO measurements.
- Runbook and executor.
- Incident or exercise review.

Evidence should cover preconditions, execution process, and final outcome.

## 3. Classifying Documents in a Readiness Package

Each document should have a clear type and purpose so readers know what it proves.

| Document Type | Main Content | What It Can Prove |
|---|---|---|
| Strategy / Plan | Goals, options, schedule, responsibilities | Intent and proposed/approved approach |
| Design / Architecture | Components, flows, boundaries, dependencies | Intended design or reviewed design |
| Procedure / Runbook | Steps, preconditions, rollback, escalation | Documented operating procedure |
| Configuration / IaC | Desired state, policies, and parameters | Configuration declared in a specific revision |
| Execution record | Commands/jobs/tests run and context | Actual action took place |
| Result / Report | Outputs, metrics, pass/fail, and findings | Outcome of a specific execution |
| Audit record | Actor, action, resource, timestamp | System-recorded event |
| Review / Approval | Reviewer, decision, scope, and rationale | An authorized person reviewed/accepted |
| Exception / Risk acceptance | Gap, impact, mitigation, expiry | Residual risk accepted conditionally |
| Operational record | Alerts, incidents, restores, deployments, or maintenance | How the system operated over a time period |

One document may hold multiple types of information, but plan sections must be clearly separated from result sections. For instance, a runbook describes the backup/restore procedure; a separate execution record proves the procedure was run.

## 4. Writing Acceptance Criteria Before Collecting Evidence

If you simply collect whatever tools happen to output, the dossier may grow thick while still failing to answer readiness questions.

### Required Elements of Criteria

A good acceptance criterion typically specifies:
- Subject to test.
- Conditions or workload.
- Testing/measurement method.
- Thresholds or expected outcomes.
- Environment scope.
- Time window or number of iterations.
- Handling for failing results.

Example:

~~~text
Claim:
  P1 alert reaches the active primary on-call.

Scope:
  service=order-api, environment=production-equivalent.

Method:
  Fire a controlled synthetic alert through the production routing configuration.

Acceptance:
  Notification delivered to the active primary rotation within 5 minutes.
  The intended recipient acknowledges within 10 minutes.
  Incident link and runbook link resolve to the correct service.

Evidence:
  Alert event ID, delivery log, acknowledgement record,
  rotation snapshot and test timestamp.
~~~

The 5- and 10-minute thresholds are illustrative. Actual thresholds must follow approved incident policy and criticality levels.

### Criteria Must Be Testable

Avoid:
- "Good performance."
- "Backup is fine."
- "Security is adequate."
- "On-call team is ready."
- "DR works."

Write instead:
- "Under the defined workload mix, throughput reaches 1,500 transaction/s for 60 minutes; p99 latency under 400 ms and error rate under 0.1%."
- "Restore from selected backup completes within 90 minutes; recovery point is no older than 5 minutes; integrity and business reconciliation pass."
- "Images with invalid signatures are rejected by admission policy; event includes actor, digest, and policy reason."
- "Primary on-call receives test page, acknowledgement is recorded, and escalation triggers when unresponsive."
- "Failover exercise measures 42-minute RTO and 2-minute RPO under the defined region-loss scenario."

## 5. Tying Evidence to the Right Service, Environment, and Version

Evidence without context can be misapplied. A passing staging test, a dashboard from another region, or an old configuration revision does not prove current production meets requirements.

### Minimum Context

Every evidence item should record:
- Service and owner.
- Environment.
- Region/zone/cluster/account/project.
- Workload or capability.
- Application version/build ID.
- Configuration/IaC revision.
- Artifact digest if applicable.
- Test/tool version.
- Start and end timestamps.
- Timezone.
- Test data or workload profile.
- Executing actor/identity.
- Reviewer and decision.
- Links to change/incident/ORR records.

### Staging vs. Production

Staging evidence can support an assessment, but limitations must be clearly noted:
- Does staging share the same topology?
- Are data volumes and traffic profiles representative?
- Do IAM, network policies, and dependencies match production?
- Are quotas, instance types, and storage tiers equivalent?
- Are there different feature flags or integration sandboxes?
- Which controls can only be verified in production?

Do not promote a "production verified" label from staging results. Record "staging validation passed; production validation pending" if production has not been checked yet.

### Versions and Drift

If the service changed after testing, evidence may become invalid. Link evidence to commits, builds, artifact digests, and configuration revisions. When a change affects a criterion, re-evaluate or prove the change did not invalidate the evidence.

## 6. Evaluating Evidence Quality

Not all artifacts carry equal trustworthiness. Evidence must be accurate, sourced, contextualized, and reproducible.

### Quality Attributes

- **Authenticity:** generating source and actor can be identified.
- **Integrity:** basis to trust content was not altered outside control.
- **Relevance:** directly supports the claim.
- **Completeness:** includes full context, results, and scope.
- **Accuracy:** data accurately reflects what occurred.
- **Timeliness:** still relevant to current state.
- **Reproducibility:** can re-run or reconstruct the method when needed.
- **Traceability:** traceable from claim to source, artifact, change, and reviewer.
- **Independence:** degree of reviewer independence from the executor when needed.
- **Confidentiality:** shared with the right audience and protected by classification.

### Weak vs. Strong Evidence Examples

| Weak Evidence | Why It Is Weak | Better Evidence |
|---|---|---|
| Dashboard image without timestamp | Unclear time and scope | Dashboard permalink with time range, environment, query, and data freshness |
| Comment "test passed" | No test cases/output | Test run ID, version, results, logs, and acceptance criteria |
| Ticked checklist | Does not prove steps ran | Execution record and reviewer sign-off |
| Current config file | Unknown whether runtime applied it | Config revision paired with runtime observation |
| Email saying "backup OK" | Unknown which backup or if restorable | Backup artifact ID and restore exercise report |
| Console screenshot | May lack context and hard to trace | Audit record or export with actor, resource, and timestamp |
| "Latest build" link | May point to a different run later | Fixed build ID and artifact digest |

Screenshots can be useful when UI state is necessary evidence, but include source links, timestamps, scope, and underlying records.

## 7. Distinguishing Desired Configuration from Actual State

One of the most common mistakes is treating merged IaC or YAML as proof that the running system is configured correctly.

### Desired State

Desired state may be described in:
- Infrastructure as Code.
- Kubernetes manifests/Helm values.
- Deployment specifications.
- Network/security policies.
- Autoscaling configurations.
- Backup schedules.
- Alert rules.
- IAM/RBAC policies.

These documents prove configuration was declared in a specific revision and possibly reviewed.

### Actual State

Actual state must be observed from:
- Runtime inventory.
- Cluster/cloud control planes.
- Deployment status.
- Effective policies.
- Resource configurations.
- Network flows.
- Backup executions.
- Alert deliveries.
- Identity audits.
- Service telemetry.

### Reconciliation

To verify desired vs. actual:
1. Select the resource and revision.
2. Determine the observation timestamp.
3. Retrieve actual state from an authoritative source.
4. Compare relevant fields.
5. Record drift and exceptions.
6. Verify whether controllers have reconciled.
7. Store results and reviewer.

A manifest declaring three replicas while runtime runs only two does not satisfy the capacity criterion. Documentation must reflect actual state and remediation actions, not just point to YAML.

## 8. Using Testing Evidence Correctly

Test results prove behavior only under tested conditions. Do not generalize a narrow result into a broad guarantee.

### Required Test Evidence

- Test ID and objective.
- Requirement/claim under test.
- Test cases and preconditions.
- Environment and version.
- Input/workload profile.
- Tool and tool version.
- Start/end timestamps.
- Expected result.
- Actual result.
- Pass/fail and assertions.
- Related logs/metrics/traces.
- Defects and exceptions.
- Executor and reviewer.
- Links to source/config/artifacts.
- Test limitations.

### Test Types

- Unit/integration tests: verify component behavior and interactions.
- Contract tests: verify schemas/protocols with dependencies.
- Load/stress/soak tests: verify performance and limits under specific workloads.
- Failover/recovery tests: verify behavior when losing components/sites.
- Backup/restore tests: verify data recoverability.
- Security tests: verify policies and allow/deny behavior.
- Alert delivery tests: verify detection, routing, and acknowledgement.
- Operational exercises: verify people, runbooks, and coordination.

### A Passing Test Does Not Prove Everything

Passing integration tests do not prove the service handles peak traffic. Passing load tests do not prove backups restore. A clean vulnerability scan does not prove zero vulnerabilities exist. Explicitly document scope and limitations to avoid overclaiming.

### Failed Tests Are Also Evidence

Do not delete failed tests from the record. They show:
- Criterion was not met.
- Environment/test harness had issues.
- A defect needed fixing.
- An assumption was wrong.
- Retesting was needed after remediation.

Retaining both the failed run and the subsequent passing run lets reviewers see the remediation and re-verification trail.

## 9. Evidence Across Operational Readiness Domains

Each readiness domain has appropriate evidence types. Attach claims to direct evidence instead of relying on a generic checklist to declare everything ready.

### Ownership and Support

Claim: "The service has an owner and the on-call team can take incidents."

Evidence may include:
- Service catalog record and owner.
- Active on-call rotation.
- Page test and acknowledgement.
- Escalation test.
- Support agreement/contact verification.
- Handover records and training exercises.

### SLI/SLO and Observability

Claim: "The team can measure service experience and detect SLO breaches."

Evidence:
- SLI definitions and queries.
- SLO targets/windows.
- Dashboards with data freshness.
- Alert rules and routing.
- Synthetic tests.
- Alert delivery/acknowledgement.
- Sample incident or exercise records.

### Capacity and Performance

Claim: "The service handles target workload."

Evidence:
- Workload models and datasets.
- Load test reports.
- p50/p95/p99 latency, throughput, and error rates.
- CPU/memory/IOPS/network saturation.
- Autoscaling/quota evidence.
- Capacity forecasts and headroom.
- Degraded-mode tests.

### Security and Network

Claim: "Only authorized workloads and identities can access."

Evidence:
- Network policy/firewall revisions.
- Effective rules/flow logs.
- IAM/RBAC reviews.
- Allow/deny tests.
- Artifact signature/provenance verification.
- Secret rotation/revocation exercises.
- Audit events.

### Backup, Restore, and DR

Claim: "Data and service can recover within targets."

Evidence:
- Backup policies and job records.
- Backup artifact identity/integrity.
- Restore tests.
- Recovery point measurements.
- RTO/RPO timelines.
- Data reconciliation.
- Failover/failback exercises.
- Residual risk approvals.

### Incident Response and Continuity

Claim: "The team can coordinate and recover when incidents occur."

Evidence:
- Incident policy and severity rubric.
- Runbook revisions.
- Tabletop/simulation records.
- Incident timelines.
- Communications tests.
- Escalation acknowledgements.
- Post-incident action closures.

## 10. Distinguishing Runbook Docs from Evidence That a Runbook Works

A runbook describes how to handle an issue; it does not prove steps remain valid or that responders can execute them.

### Runbook Plan

Should include:
- Triggers and symptoms.
- Scope/preconditions.
- Required roles/access.
- Diagnostic steps.
- Mitigation and recovery.
- Expected results.
- Stop conditions.
- Rollback.
- Escalation.
- Evidence to collect.

### Runbook Validation

To prove a runbook works:
1. Pick a representative scenario.
2. Have an on-call responder or someone other than the author execute it.
3. Use appropriate permissions and environment.
4. Record timing, succeeded/failed steps, and questions raised.
5. Verify expected results.
6. Log errors, missing permissions, or broken links.
7. Update the runbook and re-run affected parts.
8. Record the reviewer and verified revision.

If only the author can execute it because they know implicit steps, the runbook is not ready for handover.

## 11. Production Evidence and Operational Data

Production evidence reflects the real system, but handle sensitive data, sampling, and observability limits carefully.

### Operational Evidence

- Metrics by service/environment/region.
- Logs and traces with correlation IDs.
- Deployment and configuration history.
- Alert events and acknowledgements.
- Incident records.
- Backup/restore executions.
- Capacity/resource inventories.
- Error budget consumption.
- Change records.
- Access/audit events.
- Verified customer-impact measurements.

### Context and Data Freshness

Every dashboard or export needs:
- Time range and timezone.
- Query/filter.
- Service/environment.
- Region/tenant scope if applicable.
- Data source.
- Sampling/aggregation caveats.
- Data-through timestamp.
- Export/generated timestamp.

A live dashboard today does not prove state during an older incident. A log query over a broad time range may mix services or environments. Evidence must state filters and exact time windows.

### Synthetic vs. Real-User Evidence

Synthetic tests exercise defined journeys from probe vantage points. Real-user telemetry reflects actual traffic experiences but may be sampled or miss certain user cohorts. Both complement each other; do not fully substitute one for the other.

## 12. Ensuring Evidence Provenance and Integrity

Evidence needs trustworthy origins and protection against uncontrolled modification.

### Provenance

Record:
- System generating the artifact.
- Actor or workload identity.
- Tool/version.
- Job/run ID.
- Source revision.
- Artifact/config digest if relevant.
- Timestamp and timezone.
- Parent record or change ID.
- How the artifact was exported.
- Reviewer.

### Integrity

Can use:
- Versioned artifact storage.
- Read-only access after review.
- Checksums/hashes for exported files.
- Digital signatures/attestations if appropriate.
- Audit logs for uploads/downloads/deletes.
- Retention/immutability policies.
- Change history.
- Backups and access reviews.

A checksum proves content has not changed since the checksum was recorded; it does not prove the original content was accurate or the source trustworthy. Provenance and verification are both required.

### Avoiding Self-Certified Evidence

The author of a plan should not merely mark "verified" without results or a reviewer. For critical claims, involve an independent reviewer or authorized role. The degree of independence must align with policy, risk, and separation of duties.

## 13. Managing Validity Windows and Freshness

Evidence may be true at collection time yet no longer valid after a change. Manage expiration and invalidation conditions.

### Freshness by Evidence Type

- On-call rotation: changes continuously; link to the active directory and test periodically.
- Certificates: track expiry/rotation.
- Load tests: re-review when workload, instance types, or architecture change.
- Backup/restore: rehearse on cadence and after data/engine changes.
- Security policies: review after IAM, network, or admission changes.
- Dependencies/contacts: review when vendors or owners change.
- Cost baselines: update when traffic, pricing, or allocation change.

There is no single validity period for all evidence. Owners must set review dates or triggers per control type.

### Expired Evidence

When evidence becomes stale:
- Mark it stale or superseded.
- Retain the old version for historical traceability.
- Create a retest/review request.
- Link the new version.
- Do not use old versions to assert current state.
- Note which claims are affected.

Historical evidence can still be useful for postmortems even when no longer valid for current readiness assessment.

## 14. Handling Gaps, Exceptions, and Risk Acceptance

Not every criterion passes immediately. Records must accurately describe gaps and decisions without turning "has a remediation plan" into "passed."

### Decision Statuses

- **Pass:** evidence satisfies the criterion within defined scope.
- **Fail:** evidence shows the criterion is unmet.
- **Not tested:** verification not yet performed.
- **Not applicable:** clear rationale why the criterion does not apply.
- **Accepted exception:** criterion unmet, but authorized role accepts bounded risk.
- **Pending:** awaiting evidence/review.
- **Stale:** evidence is no longer fresh enough to support the claim.

### Exception Record

Should record:
- Affected criterion.
- Gap and existing evidence.
- Impact/likelihood and scope.
- Compensating controls.
- Owner and remediation deadline.
- Expiry/review date.
- Risk acceptor and authority.
- Conditions to revoke the exception.
- Whether the decision impacts go-live.

An action item saying "will verify after go-live" is not evidence and is not automatically a risk acceptance. If the criterion is a blocker, obtain an explicit decision from an authority permitted to accept it or defer deployment.

### Do Not Hide Failures

Retain failed results, defects, and retests. A dossier containing only the final passing run can hide test scope gaps or unresolved issues. Record relationships between failed runs, remediation changes, and successful retests.

## 15. Designing an Evidence Repository and Linking Structure

Evidence must be easy to find, properly permissioned, and stably linked.

### Reference Structure

~~~text
service-readiness/
  service-profile/
    ownership-and-support
    architecture-and-dependencies
  reliability/
    sli-slo
    capacity-and-performance
    backup-and-restore
    disaster-recovery
  operations/
    dashboards-and-alerts
    runbooks
    incident-exercises
  security/
    network-and-identity
    artifact-provenance
    access-reviews
  release/
    build-and-deployment-records
    change-approvals
  orr/
    criteria-matrix
    evidence-index
    decisions
    exceptions
~~~

Actual structure can follow organizational tooling. What matters is that every item has a stable ID/link and metadata, independent of personal bookmarks.

### Evidence Index

An index should show:
- Evidence ID.
- Claim/criterion ID.
- Title and type.
- Canonical location.
- Service/environment/version.
- Owner.
- Timestamp.
- Reviewer/status.
- Classification/access.
- Freshness/expiry.
- Related change/incident.
- Supersedes/superseded by.

### Links Do Not Replace Descriptions

Do not just list 30 URLs. For each link, explain which claim it supports and what reviewers should inspect. For dynamic dashboards, record queries/time ranges; for immutable artifacts, record build IDs/digests.

## 16. Evidence Collection and Verification Workflow

Use the following workflow for each claim:

1. **Define the claim.** Write the conclusion to prove.
2. **Define the criterion.** Specify thresholds and pass/fail conditions.
3. **Define scope.** Service, environment, region, version, and time.
4. **Select source.** Identify the authoritative system generating evidence.
5. **Execute check.** Run tests or observe per defined method.
6. **Collect artifacts.** Save results, logs, metrics, audits, and metadata.
7. **Verify quality.** Check provenance, integrity, completeness, and freshness.
8. **Reconcile against criterion.** Pass/fail/not tested/exception.
9. **Review.** Authorized reviewer confirms results and limitations.
10. **Link.** Attach evidence to the index, requirements, changes, and ORR.
11. **Track gaps.** Assign owner, deadline, and retest.
12. **Revalidate.** Re-run when changes affect the claim.

~~~mermaid
flowchart TD
    A["Readiness claim"] --> B["Acceptance criterion"]
    B --> C["Scope and method"]
    C --> D["Execute or observe"]
    D --> E["Collect evidence artifact"]
    E --> F["Check provenance, integrity and freshness"]
    F --> G["Compare with criterion"]
    G --> H{"Result"}
    H -->|Pass| I["Reviewer verifies and links evidence"]
    H -->|Fail| J["Record gap and remediation"]
    H -->|Not tested| K["Keep pending; do not claim verified"]
    J --> L["Retest after change"]
    L --> E
    I --> M["ORR decision"]
~~~

## 17. Sample Evidence Record

The template below illustrates how to record a claim, criterion, and artifacts. Replace IDs, URLs, and values with real sources.

~~~yaml
evidence_record:
  evidence_id: EV-ORDER-ALERT-001
  service: order-api
  owner: commerce-platform
  claim:
    id: ORR-OBS-004
    statement: "P1 alert reaches the active primary on-call"
    state: verified

  criterion:
    description: "Notification delivered within 5 minutes and acknowledged within 10 minutes"
    scope:
      environment: production-equivalent
      region: region-a
      configuration_revision: "git-sha-or-config-version"
    method: "Controlled synthetic alert through configured routing"

  execution:
    run_id: "alert-test-run-2026-12-01-001"
    actor: "synthetic-test-identity"
    tool: "approved-alert-test-tool"
    tool_version: "x.y.z"
    started_at: "2026-12-01T10:00:00Z"
    completed_at: "2026-12-01T10:04:00Z"
    result: pass

  artifacts:
    - type: alert-event
      reference: "immutable-alert-event-reference"
      checksum: "sha256:example"
    - type: delivery-record
      reference: "delivery-log-reference"
    - type: acknowledgement
      reference: "ack-record-reference"

  verification:
    reviewer: "reliability-reviewer"
    reviewed_at: "2026-12-01T11:00:00Z"
    decision: pass
    limitations:
      - "Exercise used the production-equivalent routing configuration"

  lifecycle:
    collected_at: "2026-12-01T10:05:00Z"
    last_verified: "2026-12-01"
    review_due: "YYYY-MM-DD"
    status: current
    related_change: "change-reference"
    classification: internal
~~~

The template is an illustrative structure. Do not place tokens, secrets, raw customer payloads, or URLs with sensitive credentials into records. Sample checksums do not replace real artifact checksums.

## 18. Example: A Backup Plan Does Not Mean Restore Is Verified

A service profile states: "Database is backed up daily and can recover within two hours." ORR must break this into smaller claims.

### Planning Documentation

- Backup policy specifies daily full backups and log backups.
- Target RPO is 15 minutes.
- Target RTO is 2 hours.
- Runbook describes how to restore into the DR environment.
- Database team is designated as owner.

These documents prove intent, design, and ownership have been described. They do not prove backup jobs ran, artifacts are valid, or restores meet RTO/RPO.

### Execution Evidence

- Backup job records show successful runs and backup IDs.
- Storage metadata confirms artifact existence and retention.
- Integrity checks confirm artifacts are readable.
- Restore exercise records start/end times and recovery point.
- Database validation and business reconciliation pass.
- Application smoke test completes.
- Reviewer reconciles results against RTO/RPO.

### Properly Scoped Conclusion

If backup jobs succeed but no restore has occurred, the appropriate claim is "backup execution observed; restore capability not yet verified." Never write "backup/restore ready."

If restore passes in staging without production-equivalent evidence, clearly document scope. ORR can assess risk or require extra testing based on criticality.

## 19. Example: A Capacity Plan Does Not Mean Target Throughput Is Achieved

An architecture document plans for Order API to run 20 pods, each handling 100 request/s, totaling 2,000 request/s.

### What Design Docs Prove

- Capacity model is proposed.
- Replica counts and resource requests are declared.
- HPA has target metrics.
- Database connection pools have planned limits.

### What Needs Verification

- Does the cluster have enough quota and node capacity?
- Does runtime actually schedule enough pods?
- Does pod placement meet zone requirements?
- Can the database, cache, and network handle the workload?
- Do load tests meet throughput, p99 latency, and error-rate targets?
- Does autoscaling finish within the required time?
- When a dependency slows down, do retries cause cascading load amplification?

### Conclusion

If load tests reach only 1,600 request/s, the capacity model cannot be used to claim 2,000 request/s is proven. Record the test profile, bottlenecks, and gaps; after tuning, retest against the same criterion.

## 20. Example: An Incident Response Plan Does Not Mean the On-Call Team Is Ready

A runbook states primary on-call must receive P1 pages and start investigating within 10 minutes. The doc has contacts, escalations, and a severity rubric.

To verify:
- Trigger a test alert.
- Confirm routing selects the active rotation.
- Record notification delivery.
- Confirm acknowledgement.
- Test escalation when primary does not respond within the test window.
- Check runbook links and access permissions.
- Record timestamps, actors, results, and gaps.

If the alert rule exists but notifications do not reach the right rotation, the claim "P1 response ready" is unmet. If the test ran using an admin user with broad permissions, re-verify using the actual on-call role.

## 21. Distinguishing Evidence from Approvals and Risk Acceptance

Approval is a decision by an authorized person; evidence is information supporting the decision. A signature does not make a technical result true without underlying data.

### Three Layers to Keep Separate

1. **Evidence:** what happened and how it was observed.
2. **Assessment:** whether results meet the criterion and what limitations exist.
3. **Decision/approval:** authorized person decides pass, exception, defer, or reject.

For example, a load test whose p99 latency exceeds target is evidence. A reviewer concluding the performance criterion fails is assessment. Business/service authority accepting a degraded launch with a traffic cap and expiry is risk acceptance. Do not change the test result to pass just because an exception was approved.

### Approvals Need Context

- Approver and role.
- Scope and version.
- Approved claim/criterion.
- Evidence inspected.
- Decision and rationale.
- Conditions or constraints.
- Expiry/review date.
- Person accountable for follow-up.

## 22. Protecting Data and Controlling Evidence Access

Evidence can contain more sensitive data than planning documents: logs, traces, screenshots, customer impacts, security findings, identity audits, or internal configurations.

### Classification and Minimization

- Never store secrets/tokens/private keys.
- Redact personal data and unnecessary payloads.
- Use synthetic/test data whenever possible.
- Extract only log or metric slices needed for the claim.
- Restrict exploit details or topology info by audience.
- Do not embed credentials in URLs.
- Record classification and owner.

### Access Control

- Reviewers have read permissions scoped appropriately.
- Editors and approvers are separated when needed.
- Audit downloads/shares/deletions.
- Use permissioned links instead of copying files into broad channels.
- Have a JIT process for restricted evidence.
- Revoke access once purpose ends.
- Ensure incident-critical evidence is not lost to automated cleanup.

### Retention

Retention must align with policy, contracts, and investigation/audit needs. Historical evidence may need longer retention than live dashboards. When deleting, ensure compliance with legal holds or incident investigations.

## 23. Keeping the Evidence Index Updated and Traceable

An ORR involves many claims, owners, and artifacts. An index lets reviewers see each claim's current status and where its evidence lives.

### Traceability Matrix

| Claim ID | Claim | Criterion | Evidence ID | Status | Reviewer |
|---|---|---|---|---|---|
| ORR-OWN-001 | Service has owner and on-call | Owner confirmed; page test passes | EV-OWN-001 | Pass | Ops reviewer |
| ORR-SLO-002 | SLIs/SLOs are measurable | Queries and dashboards have data freshness | EV-SLO-002 | Pass | SRE reviewer |
| ORR-CAP-003 | Capacity meets peak target | Load test meets throughput/latency | EV-CAP-003 | Pending | Performance reviewer |
| ORR-BKP-004 | Restore meets RTO/RPO | Restore and integrity tests pass | EV-BKP-004 | Fail | Data owner |
| ORR-SEC-005 | Unauthorized deployment blocked | Negative test denied | EV-SEC-005 | Pass | Security reviewer |

Status must reflect current results. Pending or Fail must not be presented as Pass just because an action was created.

### Bidirectional Links

- Claims point to evidence.
- Evidence points back to claims/criteria.
- Evidence links changes/tests/incidents.
- Decisions link reviewed evidence.
- Exceptions link gaps and remediation.
- New versions explicitly reference superseded ones.

This helps reviewers trace the basis for decisions and helps teams update records after changes.

## 24. Integrating Plan/Evidence Distinction into Operational Readiness Reviews

ORR must verify whether each critical claim has evidence of the right type, right scope, and current validity.

Questions to answer:

- Do records distinguish planned, configured, observed, verified, and accepted states?
- Does each claim have a testable criterion?
- Does evidence directly support the claim or is it merely related documentation?
- Are source, actor, timestamp, environment, and version recorded?
- Do test reports contain expected/actual results, workload, and limitations?
- Are failed tests and remediation histories retained?
- Has desired state been reconciled with actual state?
- Has staging evidence been mistakenly labeled production verified?
- Have runbooks been tested by operators?
- Do backup/restore, DR, alert routing, and access have execution records?
- Are provenance, integrity, access, and retention protected?
- Does evidence have review dates or expiration triggers?
- Do exceptions have owners, rationales, compensating controls, and expiries?
- Are approvals separated from evidence and assessments?
- Does the traceability matrix link claims, criteria, evidence, and decisions?
- Can reviewers open artifacts and reproduce results?

Three overall statuses can be used:

| Status | Documentation and Evidence Conditions |
|---|---|
| **Ready** | Critical claims have suitable criteria and evidence, reviewed, valid, and traceable |
| **Ready with actions** | Non-blocking gaps are documented, with bounded evidence, owners, deadlines, and valid risk acceptances |
| **Not ready** | Key conclusions rely only on plans, unverified configuration, or evidence lacking scope/provenance |

ORR must store decision records and the evidence index in an authoritative source. A complete checklist filled out via self-attestation checkboxes does not replace verification.

## 25. Maintaining Evidence After Go-Live

Readiness evidence is a point-in-time snapshot. After production changes, some claims must be re-verified.

### Revalidation Triggers

- New releases or artifact digests.
- Changes to topology, quotas, or resource profiles.
- Changes to dependencies, network, or IAM.
- Changes to SLIs/SLOs or alert thresholds.
- Changes to backups, retention, or replication.
- Changes to on-call rotations or escalations.
- Changes to vendors/contracts/subprocessors.
- Incidents or failed recoveries.
- Security findings or policy updates.
- Detected drift.
- Evidence past review due date.

### Evidence from Ongoing Operations

Post go-live, supplement with:
- SLO trends and error budgets.
- Actual capacity/traffic.
- Alert deliveries and incident records.
- Backup/restore executions.
- Access reviews and audits.
- Change success/failure rates.
- DR exercises.
- Cost/resource trends.
- Post-incident action closures.

You do not need to repeat the entire ORR after every small change. Identify affected claims and revalidate according to risk.

### Closing the Feedback Loop

When an incident or exercise uncovers a faulty runbook:
1. Record the finding and evidence.
2. Identify related claims/criteria.
3. Update documentation or configuration.
4. Re-run verification.
5. Review results.
6. Update the evidence index and freshness.
7. Feed lessons into the next release process.

## 26. Common Mistakes

**Treating ticked checklists as evidence.** Checking a box only shows the author selected a status. Link to execution/result records.

**Using plans as conclusions.** Words like "will" or "designed to" get converted into "achieved." Distinguish states and use precise verbs.

**Equating configuration with runtime.** A merged manifest does not prove the live workload runs correctly. Reconcile actual state.

**Omitting scope and version.** Passing tests may belong to an old environment or artifact. Record service, environment, revision, and timestamp.

**Keeping only passing results.** Loses defect and remediation history. Keep failed runs, fixes, and retests.

**Using context-free screenshots.** Unclear filters, timestamps, or sources. Keep permalinks and metadata.

**Treating staging evidence as production evidence.** Differences in quotas, networking, data, and identity can invalidate results. Document limitations clearly.

**Treating approvals as technical evidence.** An approver accepting risk does not make the criterion pass. Keep evidence, assessments, and decisions separate.

**Ignoring freshness reviews.** Stale evidence may no longer reflect the current service. Set expiries or revalidation triggers.

**Over-collecting sensitive data.** Evidence becomes a new leak vector. Apply minimization, redaction, and access control.

**Failing to link claims to artifacts.** Reviewers cannot tell which document supports a decision. Maintain an evidence index and traceability matrix.

**Not testing runbooks with operators.** Docs may be understandable only to the author. Require exercises and records.

## Conclusion

Planning documentation describes what the team intends to build, configure, or execute. Verified results tell you which actions actually occurred, in which environment and version, whether outcomes met criteria, and who reviewed them. Both documentation types are necessary, yet they must be labeled accurately so intent is never mistaken for readiness conclusions.

A trustworthy dossier links claims to acceptance criteria, evidence with provenance and context, assessments, reviewers, decisions, and validity windows. When ORR inspects this traceability path across ownership, SLOs, capacity, security, backup/restore, incident response, and continuity, the organization can make deployment decisions grounded in observed results, clear visibility into gaps, and transparent management of residual risk.
