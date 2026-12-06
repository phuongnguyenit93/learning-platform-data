# Automating Evidence Collection from Pipelines and Operational Systems

An Operational Readiness Review (ORR) requires evidence to confirm a service can be deployed and operated safely. Evidence is typically scattered across CI/CD pipelines, Git, artifact registries, cloud inventories, Kubernetes, monitoring, paging, incident management, IAM, backup platforms, and change management. If a team must capture screenshots, download logs, and copy metrics manually for every ORR, records quickly go stale, become inconsistent, and consume heavy reconciliation effort.

Within **DevOps Reliability Operations – Operational Readiness**, automating evidence collection pulls data from source systems, normalizes metadata, checks completeness and freshness, links evidence to services/releases/controls, and generates a traceable evidence pack. The goal is to cut repetitive work and catch readiness gaps early. Automation does not make every risk decision or replace authorized decision-makers; it provides trustworthy data for human evaluation.

## Operational Evidence and the Role of Automation

Evidence is data or records supporting a specific claim about a service. Examples:

- Claim: the release used an approved artifact. Evidence: a release record whose digest matches the artifact registry and runtime deployment.
- Claim: alerts reach the right on-call responder. Evidence: a test page with delivery, recipient, and ACK timestamps.
- Claim: backups can be restored. Evidence: a restore test record, measured duration, and integrity validation.
- Claim: the service meets its SLO. Evidence: an SLI time series over the defined window, alongside the SLO target and measurement source.
- Claim: production access is controlled. Evidence: IAM policies, access reviews, and audit events.

A document describing a procedure can prove the procedure was written. It does not prove the procedure executed successfully. Likewise, a green pipeline status only proves the steps the pipeline actually ran and checked; it does not automatically prove users can complete business workflows or operations can handle incidents.

### Distinguish automated evidence from human decisions

| Area | Can be automatically collected/checked | Requires human judgment or approval |
|---|---|---|
| Build, test, artifact digest | Pipeline results, test reports, registry metadata | Whether test scope adequately represents risk |
| Deployment | Release ID, targets, rollout result, runtime version | Whether to accept a partial rollout or exception |
| SLI/SLO | Metrics, targets, error budget, and observation window | Whether residual risk and stability are acceptable |
| Alerting | Rules, routes, test pages, delivery/ACK events | Whether alerts are actionable and properly tiered |
| Backup/restore | Backup jobs, restore tests, and integrity reports | Whether recovery targets fit business impact |
| IAM | Policies, principals, roles, and audit events | Whether access conforms to least privilege |
| Incident/action | Ticket states, severities, owners, and due dates | Whether mitigations suffice for go-live |
| Ownership | Service catalog, rosters, and team records | Whether the receiving team accepts accountability |

Systems can aggregate "sufficient data," yet go/no-go conclusions and risk acceptances must follow the organization's decision authority.

## Designing an Evidence Collection Architecture

An evidence automation architecture should separate data sources, collection layers, normalization, validation, storage, and presentation. This separation allows swapping one connector without rebuilding the entire ORR process.

~~~mermaid
flowchart LR
    A[CI/CD pipeline] --> C[Collectors / adapters]
    B[Operational systems] --> C
    C --> D[Normalize and enrich]
    D --> E[Validate schema, scope and freshness]
    E --> F[Evidence store]
    F --> G[Evidence catalog / index]
    G --> H[ORR evidence pack]
    G --> I[Readiness dashboard]
    E --> J[Collection errors / exceptions]
    J --> K[Owner and remediation workflow]
    H --> L[Human review and decision]
    I --> L
~~~

### Key components

1. **Source systems:** systems generating raw data, such as pipelines, registries, runtimes, monitoring, or incident tools.
2. **Collectors/adapters:** fetch records via controlled APIs, events, webhooks, queries, or exports.
3. **Normalizer:** transforms data into a common schema, standardizing timestamps, IDs, statuses, and units.
4. **Enrichment:** attaches service ID, component, environment, release, control ID, owner, and change ID.
5. **Validator:** checks schema, scope, provenance, freshness, completeness, and integrity.
6. **Evidence store:** stores artifacts or snapshots with metadata, access control, and retention.
7. **Catalog/index:** indexes by service, release, control, time, and status.
8. **Evidence pack/report:** compiles ORR data and highlights missing/stale/failed evidence.
9. **Workflow:** creates findings/actions for failing sources, missing evidence, or unmet controls.

You do not necessarily need nine separate services. One pipeline can implement multiple stages, provided logical boundaries stay clear for auditing, retries, and error handling.

### Event-driven and scheduled collection

Both approaches are commonly combined:

- **Event-driven:** captures evidence when pipelines finish, artifacts publish, deployments change, incidents open/close, or restore tests end. This produces near-real-time data naturally linked to event IDs.
- **Scheduled collection:** periodically fetches SLOs, access reviews, backup statuses, rosters, vulnerability states, and inventories. This detects expired data or out-of-band changes outside pipelines.

Not every source emits reliable events. Watermark- or cursor-based polling can fetch changes since the last run. Collectors must persist checkpoints and support re-runs without creating duplicate evidence.

## Cataloging Claims, Controls, and Evidence

Before writing collectors, define what ORR wants to prove. Collecting every accessible log bloats the evidence store while leaving reviewers unsure which records answer readiness questions.

### Evidence mapping

For each claim or control, document:

- Control/requirement ID.
- Question or claim to prove.
- Services/components/environments/releases in scope.
- Acceptable evidence types.
- Source system and record type.
- Verification method.
- Control owner and data source owner.
- Freshness requirement and observation window.
- Pass/fail/inconclusive conditions.
- Reviewer or decision authority.

Example mapping:

| Claim/control | Source | Evidence | Automated check |
|---|---|---|---|
| Artifact matches release | CI/CD + registry | Build ID, provenance, digest | Deployment digest matches promoted digest |
| Deployment matches scope | Deployment controller + runtime | Target list, rollout event, runtime version | Actual targets cross-checked against change scope |
| SLO met | Metrics/SLO platform | SLI time series and SLO definition | Sufficient window data, target and burn rate met |
| Alert route works | Paging platform | Test event, recipient, ACK | Matches roster and ACK within policy |
| Backup is recoverable | Backup/restore platform | Backup record and restore test | Restore succeeds, integrity check passes |
| Access is controlled | IAM/access governance | Policies, role bindings, review records | No out-of-scope or expired grants |
| Incidents have owners | Incident system | Incident record and timeline | Open incidents have commander/owner and next update |
| Runbook is current version | Document repository | Document ID, revision, approval | Link accessible and status effective |

One control may need multiple pieces of evidence. For instance, "service is recoverable" requires backup configuration, restore tests, RTO/RPO targets, integrity checks, and authorized operators. A successful backup job supports only part of the claim.

### Pre-define acceptance conditions

Do not write a collector and decide later what counts as passing. Define upfront:

- Mandatory fields.
- Scope and target coverage count.
- Timeframes or observation windows.
- Thresholds and comparison operators.
- Permitted statuses.
- Rules for handling N/A.
- Behavior when a source is unavailable.

If a condition cannot be checked automatically, mark it for manual review and name the verifier. Never let a "manual" field default to passing.

## Standardizing the Evidence Schema

Source systems use different naming and status representations. A common schema enables consistent querying, comparison, and evidence-pack generation.

### Minimum metadata

An evidence record should contain:

- **evidence_id:** unique, stable identifier.
- **service_id:** canonical service ID.
- **component_id:** related component if applicable.
- **environment:** staging, production, or other environment.
- **release_id/change_id:** release or change supported by the evidence.
- **control_id/claim_id:** related readiness requirement.
- **evidence_type:** data type, e.g., deployment, slo, alert_test, restore_test.
- **source_system:** system originating the raw record.
- **source_record_id:** ID of the event, job, test, or object in the source.
- **observed_at:** timestamp when the state/event occurred.
- **collected_at:** timestamp when the collector fetched the data.
- **valid_until:** freshness expiry if applicable.
- **scope:** targets, regions, tenants, cohorts, or resource IDs.
- **result/status:** normalized outcome.
- **producer/collector_version:** identity and version of the collection component.
- **provenance:** URI/record reference and source retrieval path.
- **integrity:** checksum, signature, or immutable version where needed.
- **classification/retention:** sensitivity level and retention period.

Separate `observed_at` from `collected_at`. A collector running today might fetch yesterday's backup status; never stamp today's date as if the backup just ran.

### Example evidence envelope

~~~yaml
evidence:
  evidence_id: evd-orders-deploy-2026-1201-001
  service_id: svc-orders-prod
  component_id: cmp-orders-api
  environment: production
  release_id: orders-api-2.8.0
  change_id: CHG-2026-118
  control_id: ORR-DEPLOY-ARTIFACT-01
  evidence_type: deployment
  source:
    system: deployment-platform
    record_id: deploy-run-88421
    uri: internal://deployments/deploy-run-88421
  scope:
    region: ap-southeast-1
    targets:
      - workload/orders-api
  observed_at: "2026-12-01T03:20:00Z"
  collected_at: "2026-12-01T03:20:08Z"
  valid_until: "2026-12-02T03:20:00Z"
  result:
    status: passed
    artifact_digest: sha256:example-digest
    rollout_complete: true
  producer:
    collector: deployment-adapter
    version: "1.4.2"
  integrity:
    algorithm: sha256
    value: example-content-hash
  classification: internal
  retention_days: 365
~~~

This schema is illustrative. URIs, digests, and IDs must be real values supplied by source systems; never fabricate digests or record IDs in real implementations. Never include secrets, tokens, private keys, or customer data payloads inside envelopes.

### Standardizing statuses

Avoid a single boolean for all outcomes. Use:

- **passed:** evidence is complete and criteria are met.
- **failed:** evidence confirms criteria are unmet.
- **partial:** only part of the scope was verified.
- **inconclusive:** insufficient data to decide.
- **stale:** evidence exceeded its freshness window.
- **missing:** mandatory evidence not yet collected.
- **not_applicable:** control does not apply, requiring rationale and verifier per policy.
- **accepted_risk:** valid risk acceptance decision exists; does not mean the control passed.
- **collection_error:** collector failed to fetch data or source errored.

Never convert collection errors into passing results. Missing, stale, partial, and inconclusive states must surface visibly in ORR packs so reviewers see limitations.

## Collecting Evidence from CI/CD Pipelines

Pipelines generate rich evidence because they know how commits, builds, tests, artifacts, and deployments connect. Emit evidence events at key checkpoints rather than storing only a final status line.

### Build and source control

Collect:

- Repository, commit SHA, and branch/tag.
- Pull request/review references and approvals.
- Build ID, pipeline run ID, and runner/tool versions.
- Build result, test suites, test counts, and failure summaries.
- Dependency lockfiles or manifests.
- Static analysis, vulnerability scans, and policy results.
- Build provenance, artifact name/version, and digest.

Collectors must distinguish tests that actually ran from configured tests that were skipped. A passing pipeline where integration tests were skipped does not prove integration was verified.

### Artifact promotion

Collect:

- Artifact registry and immutable digest.
- Signatures/provenance or attestations if used by the process.
- Linked source build and commit.
- Promotion records across environments.
- Approvals or policy decisions.
- SBOM and vulnerability scan results bound to the exact digest.

Mutable tags like `latest` or `stable` can change. Use immutable digests or versions to link artifacts across build, promotion, and deployment. Do not infer production artifacts from tag names if the registry allows overwriting tags.

### Deployment and migration

Collect:

- Change ID, release ID, and target scope.
- Deployment start/end, event time, and recorded time.
- Artifact digest and configuration revision.
- Target resources/clusters/namespaces/regions.
- Rollout strategy, batches, canary results, and approval gates.
- Migration start/end, schema revision, and results.
- Rollback/abort events if any.
- Observed runtime versions post-rollout.

Reconcile desired deployment against runtime. A pipeline may report deployment success while a node or pod lags behind. Evidence must show target-list coverage and any failing targets.

### How pipelines emit evidence

A generic model:

~~~yaml
stages:
  - build:
      emit:
        - source_revision
        - build_result
        - test_summary
        - artifact_digest
  - security:
      emit:
        - sbom_reference
        - vulnerability_scan
        - policy_result
  - promote:
      emit:
        - promotion_record
        - approval_reference
  - deploy:
      emit:
        - change_id
        - target_scope
        - deployment_events
        - runtime_version
  - verify:
      emit:
        - smoke_test
        - synthetic_transaction
        - post_deploy_sli_window
~~~

This is a logical structure, not a vendor-specific pipeline syntax. Each stage should emit events with correlation IDs and standard metadata; collectors or evidence services ingest, validate, and store records.

## Collecting Evidence from Operational Systems

Production evidence must reflect live state. You cannot rely solely on pipeline data because runtimes, alerts, incidents, and permissions change independently post-deployment.

### Service catalog and asset inventory

Collect:

- Service ID, owner, criticality, and support model.
- Component/dependency map and environments.
- Resource IDs, regions, versions, and lifecycle states.
- Rosters, escalation teams, and vendor contact references.
- Review dates and record statuses.

Reconcile catalogs against cloud/Kubernetes inventories to catch uncataloged resources or ownerless services. Never overwrite catalog owners using runtime tags if the service catalog is authoritative; raise a drift finding for owners to verify.

### Monitoring and SLOs

Collect:

- SLI definitions, SLO targets, and measurement windows.
- Time series, aggregations, and query references.
- Error budgets/burn rates.
- Dashboard IDs and alert rule revisions.
- Metric coverage, missing data, and scrape/ingestion health.
- Synthetic checks and business transaction results.

Store queries, windows, timezones, units, and label scopes. A 99.9% availability figure is meaningless without knowing which service it covers, over what timeframe, whether it counts requests or minutes, and which traffic is excluded.

### Alerting and on-call

Collect:

- Alert policy IDs, severities, enabled states, and revisions.
- Routing rules, escalation policies, and roster versions.
- Test event IDs, delivery statuses, recipients, and ACK timestamps.
- Runbook links and dashboard links.
- Silences/maintenance windows with expiries.

An existing routing config does not prove notifications deliver. Require test pages or valid delivery/ACK evidence. Avoid collecting sensitive alert payloads when metadata suffices for verification.

### Incident and problem management

Collect:

- Incident IDs, severities, services/components, and statuses.
- Opened/acknowledged/mitigated/resolved timestamps.
- Incident commanders and current owners.
- Impact, affected regions/cohorts, and customer impact summaries.
- Postmortem/action references.
- Recurrence or release linkages.

Never conclude "no incidents" simply because a collector failed to query the incident API. Distinguish zero records returned from an unavailable source or permission-restricted query.

### Backup, restore, and continuity

Collect:

- Backup policies, schedules, retention, and encryption states.
- Backup job results, recovery points, and timestamps.
- Restore test IDs, datasets/profiles, environments, and measured durations.
- Integrity validations and application-level verifications.
- RTO/RPO targets and observed results.
- DR/failover exercise results and action items.

Successful backup jobs do not prove data is recoverable. Collect backup metadata automatically, yet ensure restore evidence comes from actual restores/tests with integrity checks.

### IAM, security, and changes

Collect:

- Principals, roles, resource scopes, and grant durations.
- Access reviews and approvals.
- Audit events for sensitive privileges.
- Vulnerability findings, severities, remediation statuses, and exception expiries.
- Change approvals, approvers, maintenance windows, and outcomes.
- Security control statuses and policy revisions.

Collect only fields needed to prove controls. Never copy credentials, tokens, private keys, or full sensitive audit payloads into the evidence store.

## Correlation: Linking Pipelines to Runtime

An evidence pack is useful only when reviewers can trace commits, artifacts, deployments, runtime state, and user behavior together.

IDs to propagate end-to-end:

- Service ID and component ID.
- Commit SHA and build ID.
- Artifact digest.
- Release ID and change ID.
- Deployment run ID and target resource ID.
- Experiment/test ID.
- Incident ID and action ID.

### Example traceability chain

~~~mermaid
flowchart LR
    A[Commit SHA] --> B[Build run]
    B --> C[Artifact digest]
    C --> D[Promotion approval]
    D --> E[Release / change]
    E --> F[Deployment event]
    F --> G[Runtime version]
    G --> H[Post-deploy SLI]
    H --> I[Alert / incident / action]
~~~

If pipelines and runtimes use different release names, maintain formal mappings or correlation IDs. Never join records solely by nearby timestamps or collision-prone tag names.

### Consistency checks

Examples:

- Built digest must match promoted digest.
- Promoted digest must match runtime digest across target scope.
- Release must link to an approved change.
- Runtime scope must cover all change targets.
- Post-deploy SLI windows must start after cutover as defined.
- Release-related incidents must reference the release/change or correlate via explainable rules.

If a link breaks, mark partial/inconclusive and raise a finding. Never guess mappings.

## Checking Freshness, Completeness, and Coverage

Evidence valid at collection time can become stale by the time ORR convenes. Each evidence type needs its own freshness policy.

### Freshness

Example freshness rules:

| Evidence | Applicable freshness |
|---|---|
| Deployment/runtime version | Collected post-deployment and prior to ORR decision |
| SLI/SLO | Most recent representative window for the service |
| On-call roster | Current snapshot verified recently |
| Access review | Per policy cadence; re-checked on ownership change |
| Backup status | Aligned with backup schedule and recovery objectives |
| Restore test | Within cadence matching criticality and data changes |
| Vulnerability state | Scanned or advisory-checked close to review time |
| Runbook approval | Effective version prior to review due date |

Do not set one TTL for all evidence. Runtime metrics may need hours-old data; architecture approvals may last longer if nothing changed.

### Completeness

Verify:

- All mandatory controls have evidence or valid dispositions.
- All components/regions/tenants in scope are covered.
- Failed or unknown targets are not omitted.
- Evidence carries source, timestamp, version, and owner.
- Links are accessible with reviewer permissions.
- Skipped tests or N/A controls include rationale.
- Partial rollouts accurately reflect actual scope.

### Coverage

Coverage can be measured by:

- Percentage of controls with valid evidence.
- Percentage of components/environments with records.
- Percentage of runtime targets matching deployment scope.
- Percentage of critical alerts with tested routes.
- Percentage of critical dependencies with owners and health signals.
- Percentage of backed-up workloads with policy-compliant restore evidence.

High coverage does not guarantee quality. Flawed or unrepresentative evidence can inflate coverage without proving the claim. Combine coverage with freshness, validity, and verification.

## Handling Collection Errors and Incomplete Data

Evidence automation is itself an operational system and can fail. Design it so collector failures are never mistaken for healthy service states.

### Failure modes

- Source API timeouts or unavailability.
- Expired tokens or revoked collector permissions.
- Unhandled rate limits and pagination.
- Dropped, duplicated, or out-of-order webhooks.
- Source schema changes.
- Clock skew or ambiguous timezones.
- Collector pulling from the wrong environment/service.
- Records missing fields or source IDs.
- Expired artifact links or blocked access.
- Lost checkpoints causing duplicates or gaps.
- Evidence store write failures or checksum mismatches.

### Handling rules

1. Distinguish `zero result` from `collection error`.
2. Retry transient failures with exponential backoff and jitter.
3. Use idempotency keys to avoid duplicate writes.
4. Persist cursors/checkpoints only after durable storage confirms writes.
5. Support pagination and bound queries by scope/time window.
6. Route unprocessable error events to a dead-letter queue or quarantine.
7. Alert owners when sources go stale or collectors stop running.
8. Record schema versions and validate contracts prior to ingestion.
9. Never flip missing/error into pass.
10. Support controlled replay with a full audit trail.

### When a source is unavailable before ORR

The evidence pack must display:

- Which source is unreachable.
- Timestamp of last successful collection.
- Data scope potentially affected.
- Which controls remain inconclusive.
- Owner and estimated resolution time.
- Whether policy permits any fallback evidence.

If a source holding critical evidence is unavailable, ORR may need to defer or record a conditional decision under authority. Never reuse expired snapshots as current evidence.

## Securing and Governing Collectors

Collectors routinely read across many systems. Over-privileged collectors or insecure credential storage turn evidence automation into a new production attack path.

### Least privilege

- Use dedicated service identities per adapter or source group sharing a trust boundary.
- Grant only required read scopes and API permissions.
- Scope by service, project, environment, or resource tag where supported.
- Use short-lived credentials or workload identities where available.
- Separate evidence-reading permissions from readiness-approval permissions.
- Never let collectors mutate production resources.
- Review and rotate permissions per policy.

### Secrets and sensitive data

- Fetch secrets from a secret manager; never hardcode in pipelines or repos.
- Never log tokens/secrets in logs, exceptions, or evidence payloads.
- Redact PII, customer payloads, and sensitive incident details unless required.
- Store evidence according to classification and retention rules.
- Encrypt in transit and at rest per policy.
- Restrict downloads/exports and audit access.

### Integrity and provenance

So reviewers know where evidence came from:

- Record source system, source record ID, and collector identity.
- Store `observed_at` and `collected_at` separately.
- Record collector version and schema version.
- Use immutable object versions or checksums where appropriate.
- For attestations/signatures, verify identities and trust chains per policy.
- Retain raw records or traceable links back to sources.
- Log any transforms/enrichments that could alter data meaning.

Checksums only detect tampering relative to a reference hash; they do not prove the origin was valid. Provenance and access control remain essential.

## Generating Automated ORR Evidence Packs

Evidence packs should be generated per service, release, and review timestamp. They need a table of contents, per-claim statuses, links to raw evidence, gaps, and open decisions/exceptions.

### Suggested structure

1. **Service context:** service ID, owner, criticality, release, environment, and scope.
2. **Readiness controls:** control list, statuses, and evidence mappings.
3. **Build/release:** source revisions, tests, artifact digests, approvals, and deployments.
4. **Runtime:** inventory, configuration, health, capacity, and dependencies.
5. **Reliability:** SLI/SLO, error budget, trends, and observation windows.
6. **Monitoring/on-call:** alerts, routes, test pages, rosters, runbooks, and escalations.
7. **Recovery:** backups, restores, RTO/RPO, failovers, and exercises.
8. **Security/access:** vulnerabilities, IAM, audits, and exceptions.
9. **Incident/operations:** incidents, known issues, actions, and support model.
10. **Risks/decisions:** residual risks, risk acceptances, approvers, and expiries.
11. **Evidence quality:** freshness, completeness, source health, and limitations.
12. **Review outcome:** pass/fail/inconclusive, human commentary, and decision reference.

### Example summary table

| Control | Evidence | Freshness | Coverage | Result |
|---|---|---|---|---|
| Artifact provenance | Build + registry + deployment digest | Current | 100% targets | Pass |
| SLO readiness | SLI window and approved target | Current | Full production scope | Pass |
| Alert delivery | Test page and ACK | Current | Primary/secondary | Pass |
| Restore readiness | Restore test and integrity report | Stale | Critical database | Inconclusive |
| IAM review | Role/grant snapshot | Current | Production principals | Partial |

In this example, do not show the entire service as "ready" merely because four of five controls pass. Restore readiness is inconclusive and IAM coverage is partial; reviewers must check hard gates, risks, and authority before concluding.

### Evidence packs are point-in-time snapshots

Each pack needs:

- Pack ID and `generated_at`.
- Service/release/change scope.
- Evidence schema/report version.
- List of sources and collection watermarks.
- Record IDs, checksums, or immutable references.
- Missing/stale/error summary.
- Creator or automation identity.
- Reviewer and decision reference upon approval.

When sources change after a pack is generated, create a new snapshot or revision; never silently mutate a pack used as the basis for a prior decision.

## End-to-End Example: Automating Evidence for orders-api

Suppose `orders-api` uses Git, a CI pipeline, container registry, Kubernetes, metrics platform, paging service, incident system, and backup platform. ORR must confirm a new release is operable.

### During pipeline runs

1. Pull request merges; collector records commit SHA, reviewer approval, and pipeline run ID.
2. Build finishes; test summaries, scan results, SBOM reference, and image digest are emitted.
3. Artifact promotes; promotion record links digest to release ID.
4. Change is approved; deployment starts canary rollout.
5. Deployment controller logs targets, batches, start/end times, and rolling digest.
6. Runtime collector verifies digests and versions across all targets.
7. Smoke tests and synthetic order flows produce post-cutover evidence.

### During hypercare/operations

- Metrics collector pulls SLIs/SLOs across observation windows.
- Paging adapter pulls alert policies and test page delivery/ACKs.
- Catalog adapter confirms service owner, criticality, and roster references.
- Incident adapter pulls open incidents, severities, and current owners.
- Backup adapter pulls backup statuses and restore-test records.
- IAM adapter pulls role grants and access review statuses.
- Document adapter verifies runbook revisions, approvals, and links.

### Generating the evidence pack

The evidence service joins records by service ID, release ID, and change ID. If runtime digests fail to match promoted digests, it flags a failed control. If restore tests exceed the freshness window, it marks them stale. If the incident API times out, it flags `collection_error` instead of "no incidents." Reviewers see the source, timestamp, and owner of every gap.

### Handling a finding

Suppose an alert policy exists yet lacks a test page record for secondary on-call. The collector marks the control as missing evidence. The operations owner receives an action to run a controlled test page, after which the adapter captures delivery and ACK events. Once valid evidence is ingested, control status recalculates; the reviewer confirms the outcome, and the decision record links to the new evidence.

## Sample Evidence Collection Configuration Manifest

A manifest can declare controls to collect, sources, cadences, and freshness:

~~~yaml
evidence_collection:
  service_id: svc-orders-prod
  owner: orders-service-owner
  schema_version: "1.0"
  controls:
    - control_id: ORR-RELEASE-001
      claim: deployed_artifact_matches_approved_release
      sources:
        - system: ci-platform
          record_type: build
        - system: artifact-registry
          record_type: artifact_digest
        - system: deployment-platform
          record_type: rollout
        - system: kubernetes-api
          record_type: runtime_image
      collection:
        mode: event_and_reconcile
        freshness_minutes: 60
      validation:
        required_fields:
          - source_record_id
          - observed_at
          - release_id
          - artifact_digest
        rules:
          - compare_approved_and_runtime_digest
          - verify_target_coverage

    - control_id: ORR-ALERT-002
      claim: critical_alert_reaches_oncall
      sources:
        - system: paging-platform
          record_type: alert_policy
        - system: paging-platform
          record_type: test_delivery
      collection:
        mode: scheduled
        freshness_hours: 24
      validation:
        required_fields:
          - policy_id
          - recipient
          - delivered_at
          - acknowledged_at
        rules:
          - recipient_matches_current_roster
          - acknowledgement_within_policy

    - control_id: ORR-RECOVERY-003
      claim: critical_data_can_be_restored
      sources:
        - system: backup-platform
          record_type: restore_test
      collection:
        mode: event_and_scheduled
        freshness_days: 90
      validation:
        required_fields:
          - restore_test_id
          - started_at
          - completed_at
          - integrity_result
        rules:
          - restore_within_approved_rto
          - data_integrity_passed
~~~

This manifest is illustrative only. Freshness intervals of 60 minutes, 24 hours, or 90 days are not universal policy; substitute cadences approved per service/control. Rule syntax must be implemented in the validator and versioned. Never allow manifests to escalate source access permissions.

## Evidence Automation Implementation Process

~~~mermaid
flowchart TD
    A[List ORR claims and controls] --> B[Designate source of record and owner]
    B --> C[Design schema and evidence contract]
    C --> D[Build least-privilege adapters]
    D --> E[Pilot collection and reconcile with source records]
    E --> F[Validate scope, provenance, freshness]
    F --> G{Trustworthy evidence?}
    G -- No --> H[Quarantine, log finding and fix adapter]
    H --> E
    G -- Yes --> I[Store and index evidence]
    I --> J[Generate evidence pack]
    J --> K[Human review and decision]
    K --> L[Track gaps, actions and source drift]
    L --> B
~~~

### Implementation steps

1. **Pick one service and control group:** start with releases/artifacts, SLOs, alerts, or backups with clear sources.
2. **Designate sources of record:** specify the authoritative system per attribute, data owner, and system owner.
3. **Design the evidence contract:** schema, IDs, timestamps, freshness, results, and provenance.
4. **Build read-only adapters:** scoped by service/environment with timeouts, pagination, retries, and audits.
5. **Reconcile data:** compare collector output against source records and verify mappings.
6. **Add validation:** check completeness, target coverage, digests, timestamps, and freshness.
7. **Store and index:** use immutable references or versioning per policy.
8. **Generate reports:** display pass, fail, missing, stale, partial, and collection errors.
9. **Integrate workflows:** create owned findings/actions when evidence is missing or controls fail.
10. **Operate the collectors:** monitor health, source APIs, lag, failure rates, schema changes, and access.
11. **Expand:** add controls/sources once initial adapters prove reliable with clear ownership.

Do not automate every source simultaneously. Start with high-value claims having clear sources and independent verification paths.

## Operating Collectors as a Production Service

Evidence collectors require monitoring and ownership just like other critical integrations.

Monitor:

- Collector job success/failure and execution duration.
- Source API latency, error rates, rate limits, and availability.
- Event ingestion lag and scheduled collection delays.
- Counts of missing, duplicate, rejected, or quarantined records.
- Schema validation failures by source/version.
- Evidence freshness and control coverage.
- Evidence store availability, write latency, and retention usage.
- Credential expiries, access denials, and policy drift.
- Replay backlog and dead-letter queue age.

Alert on stopped collectors, stalled sources, evidence store failures, or abnormal coverage drops. Alerts need owners and runbooks; an evidence service must never silently stop collecting while continuing to emit normal-looking reports.

### Idempotency and replay

Use idempotency keys based on source system, source record ID, record version, or event ID. If a webhook redelivers, the collector must not create a duplicate evidence entry masquerading as a separate event. If a source record updates, store a revision or superseding link instead of overwriting history.

Replays must:

- Target explicit time ranges and services.
- Never mutate production state.
- Preserve original source event IDs and `observed_at`.
- Record a fresh `collected_at`.
- Enforce rate limits and audit trails.
- Avoid creating duplicates or falsifying freshness.

## Governing Schema and Integration Changes

Source APIs or event schemas change over time. Adapters need versioning and contract tests to catch changes before bad data enters ORR.

When a source schema changes:

- Record the source schema version.
- Check mandatory fields and semantics.
- Never silently map new fields to old fields if meanings differ.
- Maintain compatibility with historical evidence.
- Raise a finding when adapters encounter unrecognized versions.
- Assign an owner and update plan.

When replacing a source system, approve mappings from old to new sources. Never leave a control with two authoritative sources simultaneously without defining precedence and cutover timing.

## Effectiveness Metrics

Metrics should reflect evidence quality and operational value, not raw collected record volume.

- **Evidence coverage:** percentage of mandatory controls with valid evidence.
- **Freshness compliance:** percentage of evidence within its freshness window.
- **Target coverage:** percentage of components/resources in scope reconciled.
- **Collection reliability:** collection success rate per source.
- **Ingestion lag:** time from observed event to available evidence.
- **Schema rejection rate:** percentage of records rejected or quarantined.
- **Traceability:** percentage of evidence carrying source ID, timestamp, and canonical service/release ID.
- **Manual effort:** team hours spent assembling evidence packs before vs. after automation.
- **Review turnaround:** time from complete evidence to ORR decision readiness.
- **False assurance:** instances where evidence passed yet subsequent checks found the claim invalid.
- **Action closure:** percentage of automation-detected gaps resolved and verified on time.

Never hit 100% coverage by marking hard controls N/A or dropping them. Track missing, stale, partial, `collection_error`, and `accepted_risk` separately so reports tell the truth.

## Common Mistakes

- **Collecting everything without control mapping:** lots of logs, yet reviewers cannot tell what they prove.
- **Treating green pipelines as readiness:** ignores runtime, business flows, and operations.
- **Relying on a single source:** desired state or deployment events do not reflect full runtime.
- **Not using immutable IDs/digests:** mismatching artifacts, releases, or targets.
- **Conflating `observed_at` with `collected_at`:** stale data appears fresh.
- **Lacking freshness policies:** expired evidence stays in use.
- **Treating collection errors as zero records:** masks source outages or missing permissions.
- **Non-idempotent retries:** creates duplicate evidence and skewed counts.
- **Ignoring pagination/cursors:** drops records in large sources.
- **Over-privileging collectors:** opens risky paths into production.
- **Storing secrets or PII in evidence packs:** increases exposure risk.
- **Skipping schema version checks:** source changes silently mis-map fields.
- **Auto-passing N/A or missing:** conceals unverified controls.
- **Neglecting collector operations:** reports keep generating even after adapters halt.
- **Failing to preserve history:** destroys ability to explain past ORR decisions.

## Evidence Required in Operational Readiness Reviews

Reviewers should confirm:

- Mappings exist between ORR claims/controls and required evidence types.
- Every source has a system owner, data owner, and approved access permissions.
- Evidence schemas include service/release/control IDs, source record ID, `observed_at`, and `collected_at`.
- Collectors use versioning, audit identities, least privilege, and policy-compliant secret handling.
- Pipeline evidence links commits, builds, tests, artifact digests, approvals, and deployments.
- Runtime evidence verifies target coverage and live versions.
- SLIs/SLOs have definitions, targets, windows, units, and representative data.
- Alert evidence includes policies, routes, recipients, delivery, and ACKs.
- Backup/restore evidence includes actual restore tests and integrity validation.
- Incident, IAM, vulnerability, change, and ownership evidence comes from authoritative sources.
- Freshness, completeness, coverage, and provenance are validated.
- Missing/stale/partial/inconclusive/`collection_error` never auto-pass.
- Retries, idempotency, pagination, checkpoints, replay, and dead-letter handling exist.
- Source/schema changes have contract validation and adapter update workflows.
- Evidence stores enforce access control, integrity, retention, and retrievability.
- ORR packs are snapshots with ID, `generated_at`, scope, and source list.
- Gaps automatically generate owned findings/actions with due dates and verification.
- Collectors have dashboards, alerts, runbooks, and operational owners.
- Go/no-go and risk acceptance decisions remain with proper human authority.

If collectors cannot prove where data originated, fail to cover target scopes, or fail to distinguish collection errors from empty records, evidence automation is not trustworthy enough to support production decisions. ORR must document affected controls and required fixes.

## Sustaining Evidence Automation Post-Go-Live

Service owners are accountable for service claims and readiness criteria; control owners define acceptable evidence; source system owners maintain APIs, events, and data quality; integration/evidence platform owners operate collectors, schemas, and stores; security/IAM governs identities and permissions; SRE/operations monitors freshness, source health, and actions; and ORR authorities use evidence to decide under governance.

After every change to pipelines, registries, runtimes, monitoring, paging, incidents, IAM, or backup platforms, verify adapters and mappings still hold. Periodically review freshness policies, schemas, access, retention, and control coverage. When services change owners, release workflows, or architectures, update manifests and evidence pack scopes. When a collector fails, flag clearly which controls are inconclusive—never publish a readiness report assuming everything passes.

Automating evidence collection from pipelines and operational systems cuts manual toil, strengthens traceability, and surfaces readiness gaps early. When claims map to authoritative sources, evidence carries clear schemas, provenance, and freshness, collectors operate securely, and missing or failing states are reported honestly, ORR can base decisions on consistent data and continue tracking services post-go-live.
