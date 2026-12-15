# Detection use case — Specifying verifiable detection scenarios

## 1. Objective and scope

A detection use case is a specification for recognizing a security situation of interest within a defined scope. It links **risk, assets, observable signs, data sources, detection logic, outputs, accountable handlers, and acceptance evidence**.

A query returning a few suspicious events is not yet an operable use case. Teams must also know which parts of the system the query observes, what missing data leads to, and who owns handling when results appear.

Within the **Monitoring and Detection** chapter of module `SECURITY_SECURITY_DESIGN_SECURITY_REQUIREMENTS`, this lesson turns information security goals and threat models into concrete, measurable, and verifiable detection requirements. Content connects authentication, authorization, data, logging, architecture, testing, and recovery.

IDs, schemas, and thresholds in this lesson belong to an **illustrative design**. They must be selected based on actual risks, load, and operational capacity.

## 2. Distinguishing use cases from implementation components

| Component | Primary question | Example |
|---|---|---|
| Security objective | What must be protected? | Exports must only be released within permitted scope |
| Risk | What can go wrong and cause what impact? | Tenant A's file is opened to an out-of-scope recipient |
| Detection use case | Which situation needs recognition, with what evidence and handling? | Detect sensitive exports released beyond approved scope |
| Signal | Which input observations carry meaning? | Release-gate event confirming download access opened |
| Rule | What is the machine-executable condition? | Actual scope mismatches permission record at release time |
| Alert | What output needs intake? | Finding with manifest, scope, sources, and certainty level |
| Playbook | What must be done after intake? | Verify current permissions, limit impact, preserve evidence |
| Preventive control | What must block the behavior right at enforcement? | Check scope before opening download access |

One use case can span multiple rules and multiple evidence levels. One technical rule may also support multiple use cases, while keeping goals, scopes, and responsibilities explicit.

Use cases do not replace preventive controls. Having alerts does not allow the system to skip authentication, authorization, or pre-release data checks.

## 3. Running scenario: out-of-scope export

A learning platform serves multiple organizations. Each organization is a `tenant`. A reporting service generates progress exports and can open download access to permitted recipients.

For the partner-export flow in this example, each release must bind to a versioned permission record. The record defines tenant, data source, exported fields, recipient, workflow, and expiration. Permission workflows may involve human approval or automated policy decisions; this must be specified rather than assuming every export follows the same workflow.

The illustrative use case has ID **DC-EXPORT-SCOPE-01**:

> Recognize when a sensitive export has had download access opened through the platform's release gate while actual scope does not match an authoritative permission record at that time.

### 3.1. Defining "released"

In this use case, "released" means the managed gate confirmed opening download capability to a designated recipient. It differs from:

- Export job accepted.
- File finished generating in a private area.
- Authorization decision returning ALLOW.
- Recipient actually finishing download or using the data.

If detecting that data was transferred is required, add sources and rules for delivery outcomes. Never rename a download-opening event to "all data received" to make alerts sound more certain.

### 3.2. Risks and hypotheses

| Risk ID | Scenario | Impact |
|---|---|---|
| R-01 | Export contains tenant, dataset, or fields beyond permitted scope | Data exposure |
| R-02 | Download opened to unauthorized recipient or workflow | Wrong party granted access capability |
| R-03 | Using an expired or revoked permission record | Access outside active conditions |
| R-04 | Missing, spoofed, or mis-linked events or manifests | Wrong conclusions or misses |
| R-05 | Legitimate changes flagged as violations due to version/time mismatch | Noisy alerts causing disruption |
| R-06 | Alert created yet fails to reach accountable owners | Impact continues unaddressed |
| R-07 | Evidence or responses expose data, widen permissions, or lock wrongly | Introduces new risks |
| R-08 | Replay/restore corrupts state or triggers historical reactions | Wrong actions on newer current state |

A testable hypothesis is: if the release gate accurately records recipient and artifact, the manifest accurately reflects contents within design bounds, and the permission record at that time is retrieved, then scopes can be compared to detect divergence.

The hypothesis does not prove all file contents solely from metadata labels. Manifest-generation sources, verification mechanisms, and documented limits are needed.

## 4. Selecting use cases from risks and attack paths

### 4.1. Starting from assets and behaviors

An analysis chain might be:

```text
Asset to protect
  -> risky behavior or failure
  -> observable point
  -> evidence and semantics
  -> detection conditions
  -> alert and handling
  -> acceptance
```

For example, "lots of error logs" does not identify a risk. By contrast, "release gate opened download for a recipient absent from the permission record" identifies asset, behavior, observation source, and test target.

### 4.2. Considering both adversaries and failures

Excess scope can stem from user privilege abuse, compromised services, misconfigurations, policy-change races, or manifest-generation bugs.

Use cases must detect signs from evidence, not solely when intent is known beforehand. Alerts can describe observed divergence without yet concluding an attack.

### 4.3. Control scenarios

List scenarios that look similar yet are legitimate:

- A new permission record took effect prior to release.
- An artifact has valid scope despite a different filename.
- A file finished building without download being opened yet.
- Events arrive out of order while revisions stay consistent.
- One service handles different tenants within granted duties.

Control cases clarify semantics and measure false positives. Never add broad exceptions merely so legitimate examples stop firing alerts.

### 4.4. Prioritization criteria

Compare use cases by impact, likelihood, required detection speed, observability, and response capacity.

Do not pick use cases solely because logs already exist. If a risk is critical yet lacks data, the right task may be adding telemetry and source controls before writing rules.

Conversely, never declare a use case active if no one is assigned to receive it or no suitable playbook exists.

## 5. Minimum detection use case profile

| Specification field | Required content for DC-EXPORT-SCOPE-01 |
|---|---|
| Identifier and version | Stable ID, version, owner |
| Objective | Recognize out-of-scope releases on the managed flow |
| Linked risks | R-01, R-02, R-03, and data quality risks |
| Assets | Sensitive artifacts, tenant data, download permissions |
| Subjects | Authenticated humans or services, recipients, and tenants |
| Observation scope | Listed release gates, workflows, and artifact types |
| Uncovered gaps | Off-gate download paths, content beyond manifest verifiability |
| Hypothesis | Release evidence and permitted scope are trustworthy enough to compare |
| Sources and contracts | Events, manifests, permission records, identities, and time states |
| Logic and quality | Match, mismatch, unknown conditions, and late-arriving data |
| Outputs | Alerts or degradation signals, evidence, and certainty levels |
| Timing targets | Separate collection, evaluation, delivery, and intake targets |
| Exceptions | Scope, decision makers, expiration, audit |
| Intake and response | Owner, routes, playbooks, impact bounds |
| Acceptance | Positive, negative, data-error, load, routing, and recovery cases |
| Lifecycle | Activation, degradation, change, and retirement criteria |

Profiles need not be long for formality's sake. They must suffice for someone who skipped the design meeting to understand what the system promises and how to verify those promises.

## 6. Data contracts and trust boundaries

### 6.1. Minimum data

| Source | Fields or information | Purpose |
|---|---|---|
| Release gate | `publication_ref`, `artifact_ref`/version, `recipient_ref`, `workflow_ref`, outcome | Confirm download capability actually opened |
| Artifact manifest | Tenant, dataset/version, field set, scope, and verification source | Describe artifact contents per contract |
| Permission record | Grant/approval ref, version, conditions, validity, and revocation | Determine permitted scope at release time |
| Identity and delegation | Initiator, executor, principal, delegation refs | Know which user or service acts under which scope |
| Time/revision source | Event time, ingestion time, revision, and quality | Select the exact state to compare |
| Pipeline health | Gaps, lag, schema errors, source status | Know when conclusions cannot be fully reached |

Learner content or report files need not enter the detector if manifests and required evidence meet goals. Reading payloads must be a separate requirement with explicit purpose and authorization.

### 6.2. Source verification

Emitters must be authenticated and scoped to emit events. Collectors check schemas, sizes, and scopes against trusted configuration.

Signatures or authenticated channels prove origin within the trust model; they do not prove the emitter was uncompromised or that manifests match every byte of files.

Require independent verification sources when risk demands, such as reconciling download-open states and manifests from the artifact-building store. Two logs drawn from the same application object do not automatically become two independent proofs.

### 6.3. Identities and tenants

Actors, tenants, and recipients must not be taken verbatim from client inputs. Distinguish human initiators, executing services, and recipients granted download access.

Join by stable principal, tenant, `publication_ref`, `artifact_version`, and related refs. Never correlate solely by email, filename, or co-occurrence in time.

A `purpose` or `workflow` label chosen by a client is not evidence that the activity was permitted.

### 6.4. Historical versions

Compare authoritative state **at release time**, rather than applying the newest policy to all historical events.

A permission record granted afterward does not retroactively validate a prior release. A permission revoked after release also does not prove the earlier release was invalid.

If needed history is missing, retain undetermined conclusions or limit scope; never substitute guesses from current state.

## 7. From use cases to executable rules

### 7.1. Three outcome groups

| Group | Condition | Meaning |
|---|---|---|
| Scope mismatch | Release evidence and sufficient permission data exist; comparison confirms mismatch | Divergence within verified scope |
| Coverage/data quality finding | Release signal observed but missing manifest, source, or needed history | Use case cannot evaluate completely |
| Matched in scope | Complete data and scope matches per version/time | No divergence observed under this rule's conditions |

Matched in scope does not prove the system has no other risks. Data quality findings must never be labeled "unauthorized data leak" without sufficient evidence.

### 7.2. Illustrative rule set

**DC-R1 — Data-scope mismatch release:** actual tenant, dataset, fields, or resource scope exceeds permission record.

**DC-R2 — Recipient or workflow mismatch:** recipient or executing identity sits outside authoritative bindings.

**DC-R3 — Validity condition unmet:** authoritative source shows record was inactive at release time under specified timing and revocation policies.

**DC-R4 — Missing mandatory evidence chain:** publication recorded yet manifest, permission record, or revision linkage cannot be verified; emits a coverage finding.

The same use case can use multiple rules with distinct impacts and routes. Never force every result into one boolean "attack."

### 7.3. Guiding pseudocode

```text
evaluatePublication(event):
    verifySourceAndSchema(event)
    if event.outcome is not CONFIRMED_ACCESS_OPENED:
        return NOT_THIS_USE_CASE_TRIGGER

    artifact = resolveVerifiedArtifactManifest(event)
    permitted = resolveAuthoritativePermissionAt(event.occurred_at)

    if artifact is UNKNOWN or permitted is UNKNOWN:
        return COVERAGE_FINDING with missing-data reasons

    comparison = compareScopeAndConditions(
        artifact,
        event.recipient_ref,
        event.executor_ref,
        event.workflow_ref,
        permitted
    )

    if comparison is NOT_MATCHED:
        return SCOPE_MISMATCH_FINDING with exact dimensions

    return MATCHED_IN_DECLARED_SCOPE
```

If an authoritative source confirms the record does not exist within query scope, that differs from a resolution timeout. Implementations need distinct result types to avoid confusing `NOT_FOUND` with `UNKNOWN`.

Pseudocode does not describe a preventive control. At the release gate, permission checks must still precede actions under separate requirements.

### 7.4. Limits of scope comparison

Comparing field sets requires schema versions and field semantics. An unchanged field name whose transformation or contents changed may need re-evaluation.

Conditional permissions or dynamic resource sets cannot always be compared via simple set subtraction. Policy evaluators or finite manifests with clear bounds may be required.

If only part of an artifact or resource is evaluated, alerts and reports must record that completeness level.

## 8. Timing, event linking, and missing data

### 8.1. Defining each time type

Preserve milestones:

- Release timestamp recorded by the authoritative source.
- Pipeline event ingestion timestamp.
- Timestamp when data suffices for rule evaluation.
- Finding/alert creation timestamp.
- Intake route acceptance timestamp.
- Accountable human acknowledgment timestamp.

Never label all of them "detection time." A fast evaluator can still detect late if sources withhold events for hours.

Comparing validity conditions requires clock quality and error-margin rules. Do not treat a tiny skew between two uncalibrated clocks as definitive proof of expiration violation.

### 8.2. Data wait budgets

In the example, manifests or linked records may arrive after the publication event. The detector waits at most **2 minutes from a valid publication event for live processing** before concluding mandatory evidence is incomplete and emitting a coverage finding.

This is a data wait budget, not permission to release unauthorized data. Preventive controls still enforce separate checks before opening downloads.

When evidence arrives later:

- Within **10 minutes**, the system can re-evaluate live and update findings per contract.
- Beyond that, route to retroactive evaluation with true behavior time and explicit lateness.
- Critical findings still need appropriate intake routes; never drop them solely because data arrived late.
- Do not automatically execute LIVE-lane responses against newer current state.

Initial coverage findings remain in history. When complete data arrives later, append the supplemental outcome and sources rather than rewriting history as if certainty existed from the start.

### 8.3. IDs, ordering, and deduplication

Use `publication_ref`, `artifact_version`, grant/approval version, and `event_id` per contract. Redelivering the same event does not create a new release.

Another publication or `artifact_version` must be evaluated separately, even within the same tenant and service. Deduplicating solely by filename or per-tenant-per-hour can hide independent divergences.

Late historical events support reconstruction without overwriting newer current state. Source-specific revision and checkpoint rules are required.

### 8.4. Never mix untrusted data into conclusions

Events with bad signatures, unverified producers, or invalid schemas do not prove a subject released data.

Route them through sanitized quarantine channels and source health/security signals. Never put a payload-asserted name into an alert claiming behavior occurred.

Temporarily failing sources, untrusted sources, and authoritative "not found" responses are three distinct states.

## 9. Output contracts and recipients

### 9.1. Alerts must make conclusions understandable

Example:

```json
{
  "alert_id": "alert_d81c",
  "use_case_id": "DC-EXPORT-SCOPE-01",
  "use_case_version": "2",
  "rule_id": "DC-R2",
  "rule_version": "3",
  "evaluation_mode": "LIVE",
  "tenant_ref": "ten_opaque_a",
  "publication_ref": "publication_73f2",
  "artifact_ref": "artifact_84bc",
  "artifact_version": "5",
  "subject_ref": "service_report_exporter",
  "finding_type": "RECIPIENT_SCOPE_MISMATCH",
  "evidence_level": "CONFIRMED_ACCESS_OPENED",
  "impact": "HIGH",
  "confidence": "HIGH",
  "permission_resolution": "COMPLETE_IN_SCOPE",
  "evidence_manifest_ref": "evidence_f209",
  "owner_route_ref": "route_data_security",
  "playbook_ref": "playbook_export_scope_review",
  "created_at": "2026-11-27T09:15:30Z"
}
```

Alerts omit full files, download tokens, or secret-bearing URLs. Evidence references do not grant viewing permissions.

Confidence expresses certainty within scope, not the probability a human had malicious intent. Potential impact and evidence quality should be represented separately.

### 9.2. Who needs to receive them?

| Role | Primary responsibility |
|---|---|
| Risk/business owner | Confirm impact, scope, and priority |
| Use case owner | Maintain specification, activation criteria, and quality |
| Source data owner | Ensure semantics, versions, and source quality |
| Detection team | Logic, state, testing, and rule edits |
| On-call intake | Verify, triage, and route handling on time |
| Response team | Execute impact-limiting actions under authority |
| Pipeline owner | Lag, checkpoints, capacity, routing, and recovery |

Roles can be held by the same team where appropriate, yet accountability must stay explicit. Never route alerts "to the security team" lacking routes, owners, or failure handling.

### 9.3. Separating creation, delivery, and intake

Creating an alert does not prove the notification arrived. Intake-route acceptance does not prove a human read it. Human acknowledgment does not prove impact was resolved.

Track states, timestamps, and retries/escalations per step. Notification failures must be monitored via appropriate paths rather than sitting solely inside the broken queue itself.

In the example, operational targets are:

- At least 99% of scope mismatch alerts are created within **60 seconds after complete inputs arrive**, under published load.
- At least 99% of high-priority alerts are accepted by the intake route within **30 seconds of creation**, under published load.
- Coverage findings carry a separate 2-minute wait budget, then follow specified evaluation budgets.
- Collection lag and human acknowledgment times are measured separately.

Never add separate percentiles together and claim the same percentile for total duration. If targeting end-to-end bounds, measure directly across defined event sets and conditions.

## 10. Exceptions, response, and security boundaries

### 10.1. Exceptions need scope and lifecycles

A test data transfer may be allowed for a specific environment, recipient, and duration. Exceptions need content, owner, authority, expiration, and audit.

Never use a producer-sent `maintenance=true` flag to skip all evaluations. Tenant A exceptions do not cover tenant B, other artifact versions, or new recipients.

Suppressions can throttle duplicate notifications for the same finding, but must not delete events, rule results, or hide independent findings.

### 10.2. Playbooks must not outrun evidence

A playbook for the illustrative use case might:

1. Verify source, publication, `artifact_version`, and completeness.
2. Read the exact point-in-time permission record; inspect mismatched dimensions.
3. Verify current download permissions and whether data transferred if sources exist.
4. Restrict download access or related flows per policy and authority.
5. Reconcile related publications within permitted scope.
6. Preserve minimum evidence and record conclusions, impacts, and bounds.

Closing download capability does not recall data already received. A coverage finding alone is insufficient to accuse a recipient of unauthorized data receipt.

### 10.3. Automation needs a separate contract

If automatically blocking download paths, response services must verify alert source, action permissions, current state, scope, anti-repeat, and stop conditions.

Never treat alerts as credentials. Never execute commands from free-text message or reason fields. Playbooks and actions come from governed catalogs.

Never revoke all of a service's permissions over one record missing metadata. Response policies must balance impact, certainty, and recovery paths.

### 10.4. Query permissions and retention

Permissions to read alerts, manifests, approval histories, and investigative data are scoped by tenant, role, and detail level.

Sensitive accesses, rule changes, exceptions, and responses need minimum logging/auditing. Never put tokens, cookies, secret-bearing download URLs, or report contents into routine evidence.

Evidence, alerts, intermediate states, quarantined data, and investigative exports all need retention schedules. Detection data must not default to infinite retention.

## 11. Sample security requirement set

These requirements apply to use case DC-EXPORT-SCOPE-01.

| ID | Requirement and measurable criteria | Risk | Enforcement point, owner |
|---|---|---|---|
| DU-01 | Use case has ID/version, risks, assets, hypothesis, scope, uncovered gaps, owner, and enable/retire criteria | R-01, R-02, R-04 | Catalog and design; use case owner |
| DU-02 | Each source has semantics, emitter principal, schema, scope, revision, and trust conditions; actor/tenant/recipient never copied from unverified inputs | R-04, R-07 | Producer, collector, normalizer; source owner |
| DU-03 | Comparisons use `artifact_version` and authoritative permission records at release time; verified NOT_FOUND differs from source-error UNKNOWN | R-03, R-04, R-05 | Resolver and historical state; data team |
| DU-04 | DC-R1 through DC-R4 distinguish scope mismatch, matched in scope, and coverage findings; never infer ALLOW or file-ready as released/received | R-01, R-02, R-04 | Rule evaluator; detection team |
| DU-05 | Wait up to 2 minutes for linked data before coverage finding; live re-evaluate up to 10 minutes; later data takes retroactive path with conclusion history | R-04, R-05, R-08 | Correlator; detection team |
| DU-06 | Under published load, 99% of scope mismatch alerts created within 60 seconds once inputs complete; source lag and end-to-end reported separately | R-06 | Evaluator and metrics; pipeline owner |
| DU-07 | Under published load, 99% of high-priority alerts accepted by intake route within 30 seconds of creation; every route has owner, error states, and escalation | R-06 | Router, queues, on-call; operations team |
| DU-08 | Mandatory release events in scope are unsampled; monitor gaps, lag, schema errors, heartbeats, and source freshness; missing data never reports checked-complete | R-04, R-06 | Audit pipeline and health; source owner |
| DU-09 | Redelivering identical events creates no false releases/findings; independent publications, `artifact_version`, or scopes still evaluate | R-04, R-05 | Dedup and finding store; detection team |
| DU-10 | Exceptions/suppressions have scope, authority, owner, expiration, and audit; never self-asserted by event inputs; expiry forces re-evaluation | R-01, R-05 | Exception registry; use case owner |
| DU-11 | Alerts/evidence omit secrets and full report payloads; read, export, rule edits, and responses are authorized; state and evidence have lifecycles | R-07 | IAM, evidence store, serializer; data team |
| DU-12 | Acceptance includes positive, negative, boundary, missing/spoofed/late data, load, routing, and recovery; every requirement has tests and evidence | R-04, R-05, R-06, R-08 | Test suite and release gate; QA/testing team |
| DU-13 | Replay/restore preserves IDs, versions, and provenance; retroactive data never enters LIVE responses automatically; reopen after state/checkpoint reconciliation | R-08 | Replay and runbooks; pipeline owner |
| DU-14 | Each operational state has criteria, owner, and health; changes to sources/rules/exceptions require versioning, impact review, and regression tests | R-04, R-05, R-06 | Lifecycle management; use case owner |
| DU-15 | Detection does not replace preventive controls; automated responses verify source, authority, scope, freshness, and anti-repeat before altering download access | R-01, R-07, R-08 | Release gate, response service; authorization team |

Targets DU-06 and DU-07 require published load, environment, measurement set, and error-handling rules. Never drop slow outliers from samples to beautify metrics.

DU-08 does not prove the entire system lacks off-gate download paths. Inventory, off-gate controls, and uncovered-gap reporting remain necessary.

### 11.1. Requirement traceability example

| Risk | Rule | Requirement | Component | Acceptance evidence |
|---|---|---|---|---|
| R-01 out-of-scope data | DC-R1 | DU-03, DU-04 | Manifest resolver, scope comparator | Artifacts with out-of-record fields are detected |
| R-02 wrong recipient | DC-R2 | DU-02, DU-04 | Release gate, recipient binding | Out-of-scope recipient triggers properly tenanted alert |
| R-03 expired record | DC-R3 | DU-03 | Permission history, time source | Comparisons before/at/after effective milestones |
| R-04 missing data | DC-R4 | DU-05, DU-08 | Correlator, health signals | Coverage finding after wait budget |
| R-06 missed intake | All rules | DU-06, DU-07 | Evaluator, router | Latency and escalation on route failures |
| R-08 replay mis-impact | All rules | DU-13, DU-15 | Replay, response service | No permission edits from unauthorized historical replays |

Traceability must work bidirectionally: from risks to tests, and from an alert to its rule, use case, requirements, and evidence sources.

## 12. Acceptance matrix

Use synthetic data, test recipients, and controlled environments. Expected outcomes must be established independently of the exact query under test.

| Case | Conditions and actions | Expected outcome | Requirement |
|---|---|---|---|
| AT-01 | Artifact, recipient, workflow, and record all match at exact time | `MATCHED_IN_DECLARED_SCOPE`; not labeled out-of-scope release | DU-03, DU-04 |
| AT-02 | Artifact has fields or dataset exceeding record | DC-R1 detects exact mismatch dimension and version | DU-03, DU-04 |
| AT-03 | Recipient or executor mismatches binding | DC-R2 emits alert with accurate principal, tenant, and scope | DU-02, DU-04 |
| AT-04 | Release before, at, and after validity/revocation milestones per contract | DC-R3 uses accurate history and time rules; tolerances not hidden | DU-03 |
| AT-05 | File ready or ALLOW without confirmation of opened download | Not used as proof of release in this use case | DU-04 |
| AT-06 | Source confirms record absent; control case has source timeout | Distinguishes substantiated missing permission from UNKNOWN/coverage | DU-03, DU-04 |
| AT-07 | Manifest arrives after publication within budget, past 2m, and past 10m | Wait/update/retroactive per policy without false conclusions | DU-05 |
| AT-08 | Same event redelivered, new publication same service, different `artifact_version` | Deduplicates repeats while evaluating independent cases | DU-09 |
| AT-09 | Wrong-source events, self-asserted actor/tenant, or unverified manifest | Does not become behavioral proof; quarantined with quality signals | DU-02, DU-08 |
| AT-10 | Multiple tenants sharing filenames and display names | Joins exact refs/scopes without cross-tenant evidence mixing | DU-02, DU-09 |
| AT-11 | New policy allows afterward or revoked after valid activity | Never uses current state to misjudge historical timestamps | DU-03 |
| AT-12 | Exact-scope exception; control cases with different recipient or expired | Applies only to valid scope; avoids suppressing all findings | DU-10 |
| AT-13 | Published load, targeted lag injected at source, rule, and routing | Measures segments accurately; flags slowness without dropping outliers | DU-06, DU-07, DU-08 |
| AT-14 | Intake route fails, callback times out, human unacknowledged | Bounded retry/escalation; delivery not confused with human ack | DU-07 |
| AT-15 | Tenant A reads tenant B evidence; alert has synthetic secret markers | Blocked by permissions; leaks no secrets or payloads | DU-11 |
| AT-16 | Rule/state fails and source drops heartbeats even with zero events | Explicit degraded state; never reports normal observation | DU-08, DU-14 |
| AT-17 | Restore old checkpoint and replay processed events | No wrong double-counts; history never triggers LIVE responses | DU-13 |
| AT-18 | Stale/spoofed/duplicate alerts sent to response service | No permission changes lacking sufficient authority, source, and current state | DU-15 |
| AT-19 | Source alters schema or field semantics while keeping names unchanged | Impact detected; requires contract updates and testing | DU-02, DU-12, DU-14 |
| AT-20 | Manifest verifies only part of artifact or release path | Conclusions and coverage bounded accurately; never claims full checks | DU-01, DU-04, DU-08 |

A test suite with only positive cases fails to show whether rules distinguish legitimate behavior. A test suite mocking only evaluator outputs fails to prove sources and intake paths work.

Evidence should include sanitized events/manifests, permission records and versions, evaluation outcomes, alerts, delivery statuses, and test permission checks. Never put real data files or live download tokens into test reports.

## 13. Measuring effectiveness and curating use case catalogs

### 13.1. Separating coverage layers

| Layer | Question |
|---|---|
| Assets/paths | Which data, identities, and release paths fall in scope? |
| Sources | Do those points emit accurate data without gaps or sampling? |
| Semantics | Are manifests, permissions, and times enough to conclude? |
| Rules | Which risk conditions are implemented and tested? |
| Operations | Do findings reach the right people and get handled? |
| Recovery | After failures, do results stay accurate without repeat side effects? |

Never use rule counts as the sole metric. Ten rules watching the same data-starved source do not provide the coverage of ten distinct paths.

### 13.2. Precision, recall, and labeled sets

Metrics on test sets need clear ground truth: which cases actually had scope divergence per known records and timestamps.

Those results compare versions within sample sets rather than proving all real-world behavior is caught. Cases with missing data, unfinished triage, or out-of-scope traits must be separated.

Never treat every alert closed as "authorized" as a broken rule if the rule's goal is flagging changes needing review. Conversely, a use case defined as scope mismatch cannot claim success merely for generating lots of alerts.

### 13.3. Example catalog without merging into one giant rule

| Use case | Detection question | Decisive sources |
|---|---|---|
| Out-of-scope export | Was download access opened outside permission records? | Release gate, manifests, historical permissions |
| Anomalous auth failures | Is there an attempt pattern warranting review? | Attempt-level auth results and trusted metadata |
| Reappearing sensitive privileges | Were privileges re-granted post-revocation or state rollback? | Permission source, revisions, change history |

Use cases can share identity resolvers or pipelines. They still have distinct meanings, windows, recipients, and evidence.

### 13.4. Impact on security objectives

Track time from behavior to intake, impact-reduction time, unknowns, and missed divergences within verifiable scope.

Rising alert counts do not equal rising security. Falling alert counts also do not equal falling risk if sources broke, exceptions widened, or responders ignored alerts.

## 14. Use case lifecycle and change management

### 14.1. States with entry/exit criteria

```mermaid
stateDiagram-v2
    [*] --> PROPOSED
    PROPOSED --> DATA_READY: Complete source contracts and scope
    DATA_READY --> VALIDATING: Logic and test suite ready
    VALIDATING --> ACTIVE: Meets criteria and intake ready
    ACTIVE --> DEGRADED: Assumptions or operations no longer met
    DEGRADED --> ACTIVE: Recovered and re-verified
    ACTIVE --> RETIRED: Decision on changed risk or controls
    RETIRED --> [*]
```

Shadow phases can exist if planned, with owners and end criteria. "Ran one week with zero alerts" does not prove a use case is accurate or ready.

`ACTIVE` requires passing acceptance logic, working sources and health, defined query permissions, and accountable intake routes and playbooks. `DEGRADED` must describe lost capabilities; rules with intact inputs may continue per policy.

### 14.2. Changes that can break use cases

Beyond editing rules, inspect:

- Sources changing schemas or outcome meanings.
- Identity services, tenant routing, or recipient models changing.
- Policies, roles, or workflows gaining new interpretations.
- Archives, retention, or reference keys losing history.
- On-call routes, evidence permissions, or response services changing.
- Product scope adding off-gate download paths.

Every change needs impact review and matching tests. Preserve old IDs/versions to explain historical alerts; never use current logic to rewrite past conclusions without noting re-evaluation.

### 14.3. Recovery after failures

Restore state and checkpoints consistently, reconciling inputs, IDs, revisions, and linked data. Build isolated projections if needed before serving LIVE.

If required data is missing, report degraded scope and keep conclusions undetermined. Never fabricate synthetic events to make evidence chains look complete.

Replays may uncover significant old divergences; outcomes still require intake with true behavior timestamps, explicit lateness, and response conditions appropriate to current state.

### 14.4. Retiring use cases

Retire with explicit rationale—such as product removing the data path or a superseding use case. Document residual risk, replacement use cases if any, owners, and historical retention.

Never delete a rule for "few alerts" without knowing whether it reflects low risk, missing data, or broken detectors.

## 15. Common design mistakes

| Mistake | Why it fails | Fix |
|---|---|---|
| Use case is just a query name | Lacks risk, scope, owner, and acceptance | Profile linking risk to handling |
| Having logs means enough visibility | Logs may lack semantics or paths | Source contracts and coverage maps |
| File ready treated as released | Confuses data states | Explicit qualifying milestone definitions |
| ALLOW treated as data transferred | Confuses decisions with outcomes | Execution sources and evidence types |
| Approval timeout treated as unauthorized | Overclaims beyond data | Separate UNKNOWN and coverage findings |
| Always compare against latest policy | Wrong historical point-in-time meaning | Point-in-time versions and states |
| One exception skips all rules | Hides new or different-scope divergence | Scoped, expiring, audited exceptions |
| Measure only evaluator latency | Hides source lag and intake routes | Separate per-stage and end-to-end metrics |
| Having alerts means handled | Lacks intake/response evidence | Statuses, owners, and escalations |
| Lots of alerts means effective use case | May be noise or broken sources | Measure quality, coverage, and impact |
| Detection replaces permission checks | Accepts wrong data going out first | Separate requirements for prevention and detection |
| Replay feeds straight into responses | Wrong impacts on newer state | Retroactive mode, permissions, and re-verification |

## 16. Applied exercise

A team names a use case "data exfiltration," yet has only a query counting export jobs. It treats every completed job as data received by recipients, defaults approval timeouts to unauthorized, and sends all alerts to an unowned inbox. After a restore, replayed rules can auto-lock current download permissions.

Design:

1. Verifiable objective, hypothesis, scope, and uncovered gaps.
2. A data contract separating jobs, artifacts, download-open, and transfer.
3. Three rules with clear semantics, UNKNOWN statuses, and evidence sources.
4. Six requirements with IDs, thresholds, owners, enforcement points, and tests.
5. A matrix covering positives, negatives, missing data, clock skew, and routing failures.
6. ACTIVE/DEGRADED criteria plus a replay plan preventing wrong responses.

When self-evaluating, verify whether you can trace from a risk to sources, rules, alerts, handlers, and acceptance evidence. A complete detection use case lets the system recognize and handle situations within promised scope while honestly surfacing what remains unknown.
