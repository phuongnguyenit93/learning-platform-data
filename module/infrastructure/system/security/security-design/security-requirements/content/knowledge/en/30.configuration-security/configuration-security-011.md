# Configuration drift — Specifying configuration drift control requirements

## 1. Objective and scope

Configuration drift is the divergence between the observed configuration state and the desired state applicable to the exact target, environment, and time. Drift can arise when an admin edits directly, an automated tool overrides, a process holds stale caches, a deployment uses the wrong profile, or new resources bypass the standard configuration workflow.

Not every divergence is a security incident. A release rollout may allow two configuration versions to coexist for a limited time. However, drift that disables authentication, opens admin ports, or grants extra permissions can break safety assumptions even when source code has not changed.

In the **Configuration security** chapter, this lesson focuses on turning drift risk into concrete, measurable, and verifiable security requirements. Results must link configuration, assets, threat models, enforcement architecture, alerting, recovery, and test evidence across the development lifecycle.

After this lesson, learners can:

- Define baselines and effective configuration states for each scope.
- Distinguish drift, approved changes, policy violations, and lack of observability.
- Write requirements for detecting, classifying, alerting, and remediating drift.
- Choose ways to compare configurations without exposing secrets.
- Tie requirements to tests covering data sources, latency, permissions, and recovery.

Timeframes and thresholds in examples are assumptions of an illustrative system. Projects must select values based on risk levels, system capacity, and business impact.

## 2. Distinguishing desired state, actual state, and policy

### 2.1. Four layers to track

| Layer | Meaning | Example |
| --- | --- | --- |
| Security baseline | Minimum constraints that must be satisfied | Webhooks changing payment state must be authenticated |
| Desired configuration | Approved config version for a specific scope and time | Selected production configuration version for the payment service |
| Observed state | Data gathered from platforms, resources, and applications | Env vars, network rules, IAM permissions, running revision |
| Effective configuration | Final outcome after overrides, inheritance, dynamic loads, and caching | Whether the application actually requires webhook authentication |

The four layers can differ. The config file in the repository sets authentication mandatory, yet a process environment variable overrides that value. Or a resource was updated while one instance still uses an old cache.

When evaluating, two separate checks are needed:

1. Does actual state match the valid desired configuration?
2. Do actual state and desired configuration both satisfy the security baseline?

A dangerous change merged into the repository can leave every machine "matching configuration," yet the system still violates security requirements. Drift control does not replace security reviews of the baseline itself and the approval workflow.

### 2.2. Do not assume the latest branch is what must run

Desired configuration sources must bind to an approved release or deployment decision. The latest commit may be undeployed, experimental, or unvalidated.

Identification scope commonly includes:

- Service or resource type.
- Environment, region, and cluster.
- Tenant or tenant group if configs vary.
- Application version and compatible config schema.
- Configuration revision and validity window.
- Approved exceptions or active transition windows.

If desired configuration cannot be determined for the exact scope, never conclude an object is "compliant" merely because collected data looks reasonable.

### 2.3. Drift does not automatically mean unauthorized change

| Scenario | Appropriate assessment |
| --- | --- |
| Direct out-of-band edit widens permissions | Drift requiring investigation; may be a severe security violation |
| Two revisions allowed to run concurrently during rollout | Expected variance within approved scope and deadline |
| Emergency change with valid authority and ticket | Record change; evaluate acceptance conditions and regularization deadline |
| Config matches desired state yet violates baseline | Policy violation or baseline design flaw |
| Unable to collect data or data is stale | Undetermined state, not compliance evidence |
| Secret keys rotated per policy | Valid change if within approved lifecycle rules |

An exception must have scope, accountable owner, rationale, and end deadline. "Known difference" is not enough to treat drift as accepted.

## 3. Threat model and running example

Suppose a payment platform has multiple instances, a secret-provisioning system, network configuration, and log collection. Baseline requires:

- Business authentication and authorization are always enforced.
- Webhooks must be verified before making state changes.
- Management ports must not be reachable from the Internet.
- Workloads hold only required access rights.
- Secrets must not be written to logs.
- Sensitive configuration changes require identity and audit.

During an investigation, an operator enables debug mode and edits an environment variable. Later a new instance spawns from an old template while other instances already received new configuration. The repository still holds the right config yet effective states differ across instances.

| Threat | Impact | Requirement direction |
| --- | --- | --- |
| Direct edits outside pipeline | Bypasses validation and approvals | Restrict write paths, detect changes, and audit |
| Desired baseline source modified without authority | Detector treats dangerous state as compliant | Protect sources, versions, and baseline approvals |
| Env var overrides file | Protective controls become inactive | Observe precedence order and effective values |
| Detector loses permissions or stops running | Violations exist while dashboard stays green | Monitor freshness, coverage, and collection errors |
| Old instances or uninventoried resources | Part of the system goes unchecked | Asset discovery and independent scope reconciliation |
| Auto-remediation uses overly broad privileges | Makes wrong changes or amplifies incidents | Separate duties, bound actions, and verify post-fix |
| Collecting entire configs containing secrets | Monitoring system becomes a leak vector | Minimal collection and appropriate metadata comparison |

Do not monitor application configuration alone. IAM, networking, logging, storage, trust stores, and platform policies can all change actual protection levels.

## 4. Drift control architecture

A complete control loop covers determining desired state, collection, comparison, triage, remediation, and verification.

```mermaid
flowchart LR
    B["Approved baseline and configuration"] --> E["Evaluator"]
    I["Asset inventory and live discovery"] --> C["State collection"]
    C --> E
    E --> F["Classify findings"]
    F --> A["Alert and investigate"]
    F --> R["Remediate within permitted scope"]
    R --> V["Re-collect and re-verify"]
    V --> E
    C --> O["Monitor freshness and coverage"]
    E --> L["Evidence and audit"]
    R --> L
```

### 4.1. Desired sources must be protected

> **DRIFT-BAS-01:** Every in-scope object must map to an approved baseline and desired configuration revision. Changes to sensitive baseline sources, scopes, or contents must be authenticated, authorized, audited, and validated before taking effect.

Control policy edits, source-branch switches, environment-mapping changes, and excluding assets from scope. Someone unable to edit config values could still hide violations if free to edit the comparator or asset inventory.

Signatures or digests help verify artifact content and origin without proving the content is safe or approved by the right people. Evidence chains must link artifacts to release decisions.

### 4.2. Detectors and remediators hold different privileges

Detectors normally need only read permissions and permission to emit evidence. Remediation components may hold write permissions only for explicitly permitted resources, config fields, and actions.

> **DRIFT-PRIV-01:** Collection credentials must not automatically have permission to modify configuration. Remediation privileges must be separate, scoped, and revocable.

If detectors and remediators share system-wide admin privileges, a parsing bug or stolen credential can turn the control tool into an attack path.

Authenticated reports from agents help prove the sender without guaranteeing accuracy if the agent or host was compromised. For critical assets, combine control plane data, application telemetry, and appropriate independent probes.

### 4.3. Track the unobservable portion too

Asset inventories must reconcile against live discovery sources. An instance absent from the scan list will not automatically show up as "non-compliant."

Track:

- Discovered assets lacking a baseline.
- Assets with a baseline whose state has not yet been collected.
- Collection sources whose permissions expired or returned errors.
- Stale data.
- Config versions not yet supported by the comparator.
- Decommissioned assets not yet removed from inventory.

Never lump these cases into "no drift." For sensitive assets, specify whether unverified status delays admitting traffic or requires isolation.

## 5. Meaningful comparison without over-collection

### 5.1. Textual diff solves only part of the problem

Two files with different property ordering or formatting can carry identical semantics. Conversely, two identical files do not ensure running processes use the same configuration due to environment variables, startup arguments, and remotely loaded values.

Requirements must specify:

1. Which fields are compared.
2. Which data types and schemas apply.
3. Precedence order across sources.
4. Which normalization rules are safe.
5. Which differences count as acceptable variance.
6. What status is returned when data cannot be understood.

Do not mechanically sort every array: firewall rule order or filter chain order can be semantically significant. Do not stringify every value: booleans, numbers, and strings may be interpreted differently by the application.

> **DRIFT-CMP-01:** Comparators must evaluate against approved schemas and semantics. Unsupported security fields, parse errors, or missing data must produce undetermined or violation results per policy rather than being treated as equivalent by default.

### 5.2. Verifying effective state

| Layer | What to reconcile | Limitations to recognize |
| --- | --- | --- |
| Code repo or artifact | Approved version, revision, content | Does not prove running resources loaded that version |
| Control plane | Resource config and declared policies | May not reflect processes holding stale caches |
| Runtime | Revision, profile, source metadata, and interpreted results | Observation endpoints also need protection and can lie if host compromised |
| Behavior | Unauthorized actions denied, network paths blocked | One test does not cover the entire state space |

Combining layers tests assumptions. For example, network rules look right yet an alternate proxy path still exposes the management port; a probe from an unauthorized location provides extra evidence.

Never expose entire process environments or sensitive diagnostic endpoints solely to serve drift detection. Design a minimal observation interface: revision, security predicate status, and appropriate source metadata.

### 5.3. Secrets require dedicated comparison methods

Never put secret values into evidence stores, logs, tickets, or dashboards.

Appropriate attributes to evaluate include:

- Reference to the exact secret manager and scope.
- Version within the permitted set during rotation.
- Workload permissions, expiration, and revocation status.
- Timestamp when the process received the new version.
- Evidence that old credentials no longer work per policy.

Never treat every secret change as unauthorized drift. Rotation may permit two versions during an explicit window.

Hashing secrets for storage also does not guarantee secrecy, especially for low-entropy values. If fingerprints are needed, evaluate cryptographic design, reader access, and guessability; prefer non-disclosing metadata when metadata suffices.

### 5.4. An illustrative policy specification

```yaml
policyId: CFG-WEBHOOK-AUTH-01
scope:
  service: payment
  environment: production
  component: webhook-worker
desiredState:
  source: approved-release-manifest
checks:
  - field: effectiveSecurity.webhookSignatureRequired
    valueType: boolean
    operator: equals
    expected: true
observation:
  maximumIntervalSeconds: 60
  requiredSources:
    - workload-configuration
    - runtime-security-status
decision:
  onMissingOrUnsupported: UNKNOWN
  severityOnViolation: CRITICAL
remediation:
  mode: contain-then-approved-change
```

This is a learning schema, not configuration directly compatible with a specific tool. Runtime fields must reflect effective configuration by design; merely self-reporting "compliant" without trustworthy evidence sources is insufficient.

## 6. Specifying detection, classification, and alerting

### 6.1. Detection must have time bounds

Replace "detect promptly" with concrete deadlines and measurement conditions. Account for collection wait times, processing, classification, and alert delivery.

Example for critical security configurations:

| Metric | Illustrative target | Conditions to state |
| --- | --- | --- |
| Interval between valid observations | At most 60 seconds | Applies to each in-scope asset |
| Evaluation latency after receiving observation | At most 30 seconds | Queues and comparators operating within approved capacity |
| Alert delivery latency post-detection | At most 30 seconds after detection | Notification channel with delivery confirmation |
| Total detection and notification time | At most 120 seconds | Encompasses steps above under specified operating conditions |

Total bounds mean something only if component bounds are actually guaranteed. A cron job scheduled per minute that can lag by several minutes does not meet a 60-second observation interval.

Change events can combine with periodic reconciliation scans. Events reduce latency; reconciliation catches dropped events or changes bypassing event emission.

> **DRIFT-DET-01:** For critical security predicates in scope, the system must detect and send alerts within the specified deadline. Lost change events must not leave violations undetected indefinitely; reconciliation cycles must provide an additional detection path.

Acceptance criteria must inject drift at various points in the cycle, including immediately after a scan, and measure alert delivery time to recipients.

### 6.2. Separating change, observation, and detection timestamps

Record these milestones:

- Last time observed and confirmed valid.
- Change timestamp if reliable audit evidence exists.
- Timestamp when the violating state was observed.
- Timestamp when the evaluator created the finding.
- Alert sent, acknowledged, and remediation-completed timestamps.

With periodic snapshots alone, you typically know only that the violation appeared between the last good observation and the failing observation. Never call the detection timestamp the exact moment an attacker modified configuration.

Time sources and clock skew must fit required measurement accuracy. Dashboards must display evidence freshness, not merely when the UI was opened.

### 6.3. Classifying by impact, not field count alone

A single-character change disabling authentication can be far more severe than hundreds of deployment-label differences.

Classification should weigh:

- Affected assets and data.
- Reachability from untrusted sources.
- Newly granted privileges or lost controls.
- Number of tenants, instances, and regions involved.
- Signs of unauthorized changes or exposed credentials.
- Whether the state falls under a valid exception or release window.

Never automatically downgrade severity merely because the change came from an admin account. That account could be compromised or misoperated.

### 6.4. Repeated detections, exceptions, and preventing concealment

Each finding needs a stable identifier by asset, predicate, and scope to correlate observations. While a violation persists, avoid spawning unlimited separate tickets; still update timestamps and fresh evidence.

Exceptions apply only when all conditions match, unexpired, and owned. Never use broad wildcards to ignore all drift in an environment merely because a release is underway.

> **DRIFT-EXC-01:** Exceptions must have mandatory scope and expiration. Past expiration, persisting drift must be re-evaluated and signaled per policy, never auto-renewed or automatically promoted into the baseline.

Manually closing a ticket does not mean the resource was remediated. Distinguish workflow status from observed technical state.

## 7. Controlled remediation and recovery

### 7.1. Choosing responses by severity and reversibility

Three approaches can be used:

1. **Alert and investigate:** suitable when evidence is incomplete or changes carry complex dependencies.
2. **Isolate or reduce impact:** block access sources, stop new tasks, or drain instances from traffic per policy.
3. **Restore configuration:** apply the approved state once safety conditions are met.

Do not assume every drift should be auto-fixed. A reset operation can lose data, mass-restart instances, or restore revoked credentials.

If an old secret was exposed, "reverting to the old baseline value" can push the system back into danger. Update desired configuration through a controlled workflow and provision new credentials instead.

### 7.2. Conditions for automated remediation

> **DRIFT-REM-01:** Auto-remediation may execute only for allowlisted drift types, resources, and configuration fields. Prior to writing, verify current state, desired version, and conflicts; after writing, re-verify via effective state or matching behavioral evidence.

Conditions should include:

- Valid baseline compatible with running versions.
- No active exception or valid rollout disrupted by the action.
- Bounded change scope and failure-handling plan.
- Does not require restoring revoked secrets or skipping mandatory controls.
- Does not overwrite a newer change not yet evaluated by the tool.
- Retry caps and circuit-breaking stops when loops appear.

Conditional writes based on revisions or equivalents can be used. If state changed since observation, re-read and re-evaluate rather than writing based on stale data.

### 7.3. Avoiding controllers continuously overwriting each other

For instance, a deployment tool sets config A, a remediator sets B, and the deployment tool resets A. Such loops cause errors, waste resources, and clutter audits.

Designate field owners, coordination order, and sources of truth. When repeated conflicts are detected, stop auto-fixing per policy, alert, and preserve observability; never ramp up reconciliation frequency indefinitely.

Changing interdependent configurations requires checking ordering or atomicity. Updating trust stores before or after credential swaps, for instance, can affect connectivity during transition.

### 7.4. Post-fix verification and closing findings

A successful API update call does not prove the application applied the change. Processes may need reload, restart, or cache expiration.

> **DRIFT-VER-01:** A finding may transition to remediated only when a fresh observation satisfies the predicate. Receiving write confirmation alone must leave status as pending application or unverified.

For security incidents, also assess impact during the window the bad configuration was active. Fixing a network rule does not confirm data was never read; narrowing permissions does not confirm credentials were never misused.

### 7.5. Emergency changes are not permanent bypasses

Emergency procedures must state who may edit, scope, rationale, audit, and re-evaluation deadline. After initial stabilization, changes must move into desired state via approval or be verifiably reverted.

Never let detectors adopt current state as baseline simply because drift lasted a long time or a ticket was labeled "accepted." Editing the baseline is a separate decision requiring matching authority and evidence.

## 8. Evidence, logging, and operational metrics

### 8.1. A finding needs sufficient data to explain

A finding record should include:

- Asset, environment, and policy scope.
- Predicate ID, comparator version, and baseline version.
- Desired revision and observed revision if available.
- Outcome: compliant, violation, undetermined, or valid exception.
- Evidence source, timestamp, freshness, and trust limitations.
- Minimal diff filtered of sensitive data.
- Assignee, remediation actions, and verification result.

Never store full process environments or full secrets to create "complete evidence." Use predicate outcomes, source metadata, and references to controlled evidence.

Evidence stores and audits need appropriate read rights, write rights, retention, and anti-tampering protections. Users authorized to change configuration should not automatically be able to erase evidence of those actions.

### 8.2. Coverage requires a denominator

A "100% drift-free" rate means little if only a fraction of assets are inspected.

Report separately:

- Discovered assets and count with valid baselines.
- Assets having valid, fresh observations within deadline.
- Critical predicates evaluated.
- Counts of violations, undetermined states, and exceptions.
- Time to detect, acknowledge, remediate, and verify.
- Auto-remediation failures or conflicts.
- Overdue exceptions.

Observation coverage can be defined as in-scope assets with valid fresh data divided by total reconciled in-scope assets. Disclose denominator sources and un-discoverable portions; high rates do not prove no uninventoried assets exist.

Never use unbounded metric labels such as full diff contents or full secret references. Investigative details belong in controlled evidence stores.

### 8.3. Protecting the drift-control system itself

Monitor changes to detector permissions, observation gaps, processing backlogs, alert delivery errors, and inventory changes. Attacks may begin by disabling controls prior to modifying target configs.

> **DRIFT-OBS-01:** Loss of observation or alert delivery capability for critical assets must raise an independent signal within the specified deadline. Stale results must not continue displaying as current compliance evidence past expiration.

"Independent" must be concretely designed: if both the detector and alert sender die together, an external heartbeat monitored by another system helps. Never rely solely on the detector self-reporting it is still running.

## 9. Requirement and test traceability matrix

| ID | Addressed risk | Enforcement point | Representative acceptance criteria |
| --- | --- | --- | --- |
| DRIFT-BAS-01 | Forged or mis-scoped baseline | Policy source, approvals, and deploy mapping | Unauthorized source swaps rejected; unreleased commits do not auto-become desired state |
| DRIFT-INV-01 | Assets omitted from scope | Discovery and inventory reconciliation | New instances or baseline-less resources surface needing action |
| DRIFT-CMP-01 | Semantic miscomparison | Parser and evaluator | Semantically insignificant ordering causes no noise; meaningful rule ordering diffs preserved |
| DRIFT-EFF-01 | File right yet runtime wrong | Multi-layer collection and minimal runtime interface | Env vars or stale caches disabling controls are detected |
| DRIFT-DET-01 | Violations persist too long | Events, reconciliation scans, and alert pipeline | Post-scan drift and dropped-event drift still detected within deadline |
| DRIFT-EXC-01 | Exceptions become permanent ignores | Evaluator and exception workflow | Out-of-scope exceptions do not match; expired exceptions stop masking violations |
| DRIFT-PRIV-01 | Control tools become unauthorized write paths | IAM and workload credentials | Detectors cannot modify resources; remediators edit only permitted scope |
| DRIFT-REM-01 | Wrong fixes or overwriting new changes | Remediation orchestrator | Revision conflicts halt writes and re-evaluate; retries bounded |
| DRIFT-VER-01 | Closing findings before taking effect | Re-collection and processing state machine | API success with unchanged runtime is not yet marked remediated |
| DRIFT-OBS-01 | Monitoring lost yet reports compliant | Heartbeats, freshness, and dashboards | Revoking read rights or stopping collectors yields undetermined state and alerts |

Additional IDs in the table should be expanded into full requirements in implementation specs with owners, deadlines, priorities, and evidence locations.

Each criterion should test both technical results and protected business impact. Detecting auth config changed is one piece of evidence; confirming unauthorized requests create no side effects post-remediation is another.

## 10. Embedding drift control in the development lifecycle

### 10.1. During requirements and design

Start from security invariants: what must always hold to protect data, permissions, and availability. Map each invariant to configurations, data sources, and enforcement points.

For each predicate, answer:

- How can it be observed without leaking data?
- Can missing or invalid evidence be detected?
- When wrong, merely alert or restrict impact?
- Could remediation cause outages or data loss?
- Who resolves conflicts between desired sources and emergency states?

If no reliable observation path exists, record a design gap rather than marking "will monitor."

### 10.2. During development and deployment

Pre-deployment config checks catch bugs early without replacing post-deployment observation. Conversely, runtime auto-remediation does not replace pipeline change controls.

During a release, allowed revision sets must bind to cohorts and deadlines. Once transition ends, old revisions are no longer accepted merely for having been valid earlier.

New assets may be required to pass critical security checks before receiving traffic. For checks impossible immediately, specify pending state, deadline, and accountable owner.

### 10.3. Priority tests

Meaningful tests include:

1. File right yet environment variable overrides to violating value.
2. New control plane config yet one instance holds stale cache.
3. Alter workload role to grant extra permissions, then verify effective permissions.
4. Add an asset outside the pipeline or initial scan set.
5. Drop change events and confirm reconciliation scans still detect.
6. Revoke detector read permissions or disconnect runtime sources.
7. Feed malformed schema, missing fields, or unsupported versions.
8. Perform valid secret rotation without putting secret values in logs or evidence.
9. Let an exception expire while the violation remains.
10. Trigger concurrent changes right before remediator writes.
11. Have update API succeed yet delay reload to verify verification state.
12. Simulate a loop between two controllers and verify stopping mechanisms.

Tests affecting permissions, networks, or auth controls must use isolated environments and appropriate test data. Evidence must measure detection paths, alert targets, and post-recovery behavior.

### 10.4. During operations and system changes

Re-evaluate predicates on app upgrades, config precedence shifts, platform additions, secret manager swaps, or permission model changes. A comparator accurate for an old schema can miss differences in a new schema.

Retire expired exceptions and decommissioned assets via audited workflows. When dropping a collection source, confirm dependent requirements retain alternate evidence; never silently shrink scope to improve metrics.

## 11. Practice exercise

A document service has three deployment regions. Operations reports that config files in the repository are always right, yet occasionally an instance turns on verbose logging and a storage rule permits broader access than intended.

Build a specification containing:

1. Baselines for authentication, storage permissions, logging, and management paths.
2. Desired configuration mapping per environment, region, and release version.
3. Control plane, runtime, and behavioral observation sources for each requirement.
4. Eight requirements with IDs, owners, deadlines, and acceptance criteria.
5. Rules distinguishing violations, exceptions, valid rollouts, and missing evidence.
6. Policies for auto-remediation, conflict handling, and post-fix verification.
7. One dropped-event test scenario, one collector-permission-loss scenario, and one secret-rotation scenario.
8. Coverage reporting with clear denominators and unobservable portions.

The specification must explain why a clean repository is insufficient, why stale data does not prove current compliance, and what evidence permits closing a finding. When answers link to risks, enforcement points, and measurable behavior, configuration drift control becomes a verifiable part of security requirements throughout the system lifecycle.
