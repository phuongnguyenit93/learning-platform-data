# Configuration Requirements

## 1. Configuration Is Part of the Security Contract

A system can use an authentication library correctly yet still allow logins missing a verification step because a configuration flag was turned off. An authorization mechanism can be carefully designed yet disabled by development mode left enabled in production. In that case, the flaw resides in the actual deployment state, even if source code passed many tests.

In the **Verification framework** chapter, configuration requirements are security requirements governing how a system defines, supplies, validates, modifies, and operates configuration. The goal is to turn information security objectives and threat model outcomes into concrete, measurable conditions backed by verification evidence.

A good requirement must answer:

- Which values or constraints are mandatory in each environment?
- Who may modify them, through which channels, and under what permissions?
- How does the system handle missing, invalid, expired, or untrusted values?
- How is the actually effective configuration determined?
- Which tests prove the requirement is met, and on which version?

This lesson uses an example multi-tenant profile management service with an API, admin portal, secret store, authorization service, and deployment pipeline. Requirement IDs, time thresholds, and processes below are **illustrative specifications for a hypothetical system**, needing adjustment to the risks and operational goals of real products. They are not universal mandatory levels for every system.

## 2. Defining Scope and Configuration Types

Configuration encompasses more than a YAML file. Configuration can be assembled from deployment manifests, environment variables, startup flags, feature flags, platform policies, and admin data loaded at runtime.

| Configuration Group | Examples | Risks to Turn into Requirements |
| --- | --- | --- |
| Authentication and sessions | Additional verification steps, session lifetimes, token issuer lists | Lowering auth level, accepting out-of-policy sessions |
| Authorization | Permission enforcement mode, tenant policies, admin rights | Bypassing permission checks, cross-tenant access |
| Data protection | Enabling encryption, key references, data retention periods | Unprotected data or retention exceeding approved limits |
| Connections | Target endpoints, certificate checks, allowed source lists | Connecting to spoofed targets, leaks over prohibited channels |
| Logging and monitoring | Event types, data masking, log destinations | Losing audit trails or logging secrets |
| Operational modes | Debug flags, diagnostic endpoints, test flags | Leaking internal info, unexpected access paths appearing |
| Availability and recovery | Timeouts, retries, resource limits, fallback config sources | Resource exhaustion, recovering into insecure configs |

Distinguish:

**Desired configuration** is the approved state in the authoritative source.

**Effective configuration** is the result after applying defaults, source precedence, interpolation, and type conversion within a specific process.

**Security baseline** is the set of constraints effective configuration must obey. A baseline may specify an exact value or cross-field relationships, such as idle timeout not exceeding session lifetime.

**Drift** is divergence between desired state and actual state, or between actual state and baseline. A configuration matching its deployment manifest can still violate the baseline if the manifest itself holds unsafe values.

Verification must inspect all four aspects. Comparing files in a repository alone does not prove running state.

## 3. From Threat Model to Configuration Requirements

### 3.1. Identifying Assets and Trust Boundaries

In this example, assets needing protection include customer profiles, service access keys, admin sessions, authorization policies, and change histories.

Boundaries to examine include:

1. Configuration editors vs. configuration approvers and releasers.
2. Deployment pipelines vs. production configuration systems.
3. Secret stores vs. processes consuming secrets.
4. Admin portals vs. configuration management APIs.
5. System-wide configuration vs. tenant-specific configuration.

Every boundary needs appropriate principal authentication, permission bounds, and activity recording. Never assume someone permitted to edit an environment variable is also permitted to disable authorization checks.

### 3.2. Building Traceability Chains

A traceability chain can begin as follows:

> Objective: protect profiles across tenants → risk: an operator disables tenant checks via a config flag → requirement: production configs cannot disable tenant checking → test: every attempt to introduce the bypass flag into config is rejected prior to activation.

| Risk | Abuse Scenario | Related Requirements | Required Evidence |
| --- | --- | --- | --- |
| R-01: reduced protection | Edit production config to enable debug or turn off permission checks | CFG-02, CFG-03, CFG-04 | Baseline check results and tests attempting bad config activation |
| R-02: unauthorized edits | Read-only user calls config update API | CFG-01, CFG-06 | Authorization tests and denial events |
| R-03: secret exposure | Secret values appear in config variables, logs, or test evidence | CFG-05, CFG-09 | Secret-flow checks and redacted logs |
| R-04: inconsistent state | Some instances keep old policies after changes | CFG-07, CFG-08 | Convergence evidence, readiness, and drift checks |
| R-05: recovery reintroduces flaws | Rollback reverts to a revoked configuration | CFG-10 | Rollback drill outcomes and allowed-version checks |
| R-06: crossing tenant bounds | Tenant admin edits system-wide security parameters | CFG-01, CFG-04 | Cross-tenant tests and scoped schema checks |

Traceability must work both ways: from a requirement find the risks it mitigates, and from a risk find requirements and verification evidence. One risk may require multiple requirements; one requirement may reduce multiple risks.

## 4. Structure of a Verifiable Requirement

Do not write: "The system must support secure configuration." Implementers and testers lack an agreed basis to decide pass or fail.

A configuration requirement should include these elements:

| Element | What to Specify |
| --- | --- |
| Identifier and goal | Unique ID, protected assets, related risks |
| Scope | Environments, services, tenants, instances, and applicable config types |
| Principals | People or components permitted to execute the action |
| Triggers | Startup, deployment, reload, secret rotation, or recovery |
| Rules | Values, domains, cross-field constraints, and permitted sources |
| Failure behavior | Reject, keep verified version, drain instance from traffic, or other concrete action |
| Metrics | Start anchor, end anchor, limits, and how observed |
| Verification | Positive cases, negative cases, dependency fault tests, and evidence to store |
| Accountability | Requirement owner, implementer, and verifier |

Concrete example:

> **CFG-03:** In production, before an instance accepts traffic or activates a new configuration, the system must verify that debug mode is off, admin endpoints are not publicly exposed, and authorization checks remain enforced. If any condition fails, the new configuration must not activate. Instances lacking valid configuration must never report ready for service. Verification outputs must record requirement ID, baseline version, and config version without logging secret values.

This statement specifies check timing, pass conditions, failure behavior, and evidence. Implementation mechanisms belong in design specs yet must fulfill this contract.

Do not cram all requirements into one long sentence like the example when tracking in real tooling. Split into acceptance criteria so each condition produces an independent outcome.

## 5. Baselines and Configuration Source Contracts

### 5.1. Defining Baselines per Environment

Development, testing, and production environments may need differing values. That never means test environments can use real production secrets or arbitrarily skip authorization.

| Attribute | Local Development | Integration Testing | Production |
| --- | --- | --- | --- |
| Service access identities | Environment-specific identities | Restricted test identities | Approved operational identities |
| Data | Dummy data | Synthetic or policy-sanitized data | Authorized-scope data |
| Debug | Can enable within defined local scope | Enabled only under approved test profiles | Disabled |
| Secrets | Never use production secrets | Never use production secrets | Fetched from approved secret sources |
| Authorization checks | Enforced across flows needing verification | Always enforced | Always enforced |
| Exceptions | Bounded and never promoted to other environments | Bounded and time-limited | Per approved exception process |

If simulating authentication mechanisms in testing, treat that as a dedicated profile using dedicated identities and infrastructure. Enforce checks preventing that profile from reaching production.

Baselines also need version management. When a baseline changes, older "PASS" results do not prove new releases satisfy the updated baseline.

### 5.2. Specifying Source Precedence

The same key may appear in files, environment variables, and admin portals. Without explicit precedence rules, operators may believe debug was disabled in manifests while processes receive enabled values from another source.

In the illustrative design:

- Code defaults serve only as initial inputs; all mandatory fields still require checking.
- Security fields originate from approved, origin-verified configuration bundles.
- Environment variables may supply only allowlisted fields, such as bundle or secret references.
- Admin portals may edit only permissioned operational fields; never open direct write paths bypassing baselines.
- Effective post-merge values must still pass schema and policy validation.

Not every system must pick this exact order. The core requirement is having a clear, testable precedence order where higher-priority sources never silently weaken controls.

For remote config sources, contracts must also cover source authentication, integrity protection, version checks, and replay handling. A validly signed config may still be expired or revoked. Signature checks do not replace active-status checks.

### 5.3. Valid Schemas Alone Are Insufficient

The config example below uses references instead of secret values:

~~~yaml
environment: production
configVersion: cfg-prod-1042
baselineVersion: security-baseline-7

security:
  debug: false
  authorizationMode: enforced
  tenantIsolation: enforced

management:
  exposure: private
  requireAdditionalVerification: true

session:
  idleTimeoutSeconds: 900
  absoluteLifetimeSeconds: 28800

dependencies:
  identityProvider:
    verifyServerIdentity: true
    clientSecretRef: secret-store://production/identity/client

logging:
  securityAuditEnabled: true
  redactSensitiveFields: true
~~~

This is an illustrative application config, not a mandatory format or lesson metadata file. Secret references are dummy placeholders containing no real credentials.

Schemas can verify `debug` is boolean and timeouts are positive integers. Semantic policies must additionally verify:

- When `environment: production`, `debug` must equal `false`.
- Idle timeout must not exceed absolute session lifetime.
- `authorizationMode` and `tenantIsolation` must match permitted modes.
- Secret references must match authorized environments and service scopes.
- Unsupported fields must never be silently ignored.
- Duplicate key names in config formats must be rejected whenever they risk differing interpretations across components.

Numbers in the example illustrate cross-field relationships. When writing real requirements, state threshold rationale, user impact, and how timeouts are tested.

## 6. Illustrative Requirement Set and Acceptance Criteria

### CFG-01 — Access and Management Permissions for Configuration

**Requirement:** The system must distinguish rights to view masked configs, propose changes, approve, and activate. Every action must be authorized server-side within exact environment and tenant scope.

**Acceptance Criteria:**

- Read-only users cannot update via UI, API, or direct calls to config management channels.
- Tenant A admins cannot read or modify tenant B's configs even if knowing resource IDs.
- Tenant admin roles lack permission to alter system-wide security policies.
- Machine-to-machine channels use dedicated identities with least privilege; never share operator credentials.
- Accepted or denied operations leave evidence sufficient to attribute subject and action per logging policy.

**Verification:** Role × action × resource matrix tests, including requests altering tenant IDs and calls bypassing the UI.

### CFG-02 — Type, Range, and Semantic Validation

**Requirement:** All configuration must be validated prior to activation against versioned schemas and cross-field rules. Invalid configurations must never apply partially.

**Acceptance Criteria:**

- Reject missing mandatory fields, wrong types, out-of-range values, duplicate keys, and unsupported keys.
- Reject invalid relationships, such as idle timeout exceeding absolute session lifetime.
- Mandatory fields never accept empty strings and convert into protection-weakening defaults.
- Error messages specify field path and rule code without returning secrets.
- Pipeline and runtime config parsers interpret security-relevant values consistently.

**Verification:** Valid, invalid, and boundary datasets; tests probing interpretation mismatches between pre-deploy checks and runtime.

### CFG-03 — Production Baselines and Startup Modes

**Requirement:** Each instance accepts traffic only after its effective configuration meets the production baseline. This rule applies at both startup and reload.

**Acceptance Criteria:**

- Reject debug flags, simulated-auth profiles, and permission-bypass modes in production.
- Never expose admin endpoints against defined accessibility policies.
- Disallow disabling server identity checks on connections requiring peer verification.
- Instances lacking valid configuration never report ready for business traffic.
- Invalid updates never destroy active valid configs. Continuing with the old version remains subject to `CFG-04` validity rules.

**Verification:** Boot with invalid configs; reload invalid configs under traffic; inspect readiness and real access behavior.

### CFG-04 — Trusted Sources, Validity, and Anti-Downgrade

**Requirement:** Activate only configurations from authenticated, integrity-protected, currently permitted sources. No override source may breach baseline floor constraints.

**Acceptance Criteria:**

- Reject tampered bundles, invalid verification signatures, wrong environments, expired bundles, or revoked versions.
- Never pick an old version merely because it was once signed or ran successfully.
- Source precedence is documented and tested for each security parameter group.
- When new configs cannot be fetched, running versions continue only within specified per-group bounds.
- When no permitted version remains, the system enters its specified safe state, such as halting requests needing that policy; never synthesize permissive configs.

**Verification:** Simulate unreachable sources, tampered bundles, replayed revoked versions, and env vars trying to override prohibited fields.

State bounds explicitly for continuing verified versions. For example, authorization policies may need fresher updates than UI configs. Never share one global cache limit when parameter groups carry differing risks.

### CFG-05 — Separating Secrets from Routine Configuration

**Requirement:** Config files, change previews, and verification evidence may hold only secret references or policy-redacted data. Raw secret values are supplied solely to authorized runtime identities.

**Acceptance Criteria:**

- Zero plaintext secrets in repositories, deployment artifacts, or pipeline outputs.
- System logs no secrets in error messages, startup logs, diagnostic endpoints, or effective-config reports.
- Secret read rights are scoped by service and environment; knowing a reference grants no right to fetch values.
- Secret rotation verifies services consume the new version before retiring the old version per plan.
- Behavior when secrets cannot be fetched is clearly specified. Never replace missing secrets with empty strings, sample values, or shared accounts.

**Verification:** Inject identifiable dummy secrets in test environments, trigger fetch/connection faults, and inspect in-scope outputs. Combine with data-emission path reviews; one missed-canary scan does not prove all error paths are safe.

Masking must rest on field classifications and data structures. Searching only for names containing "password" or "token" easily misses API keys, connection strings, and differently named sensitive values.

### CFG-06 — Approving and Recording Sensitive Changes

**Requirement:** Sensitive changes—such as lowering auth requirements, editing permissions, altering data targets, or changing security logging policies—require independent approval before activation.

**Acceptance Criteria:**

- In this example's normal workflow, proposers cannot self-approve their own sensitive changes.
- Approval rules enforce at the activation channel; bypassing UI never bypasses rules.
- Change events contain principal, reason, environment, change-request ID, before/after versions, and outcome.
- Before/after diffs leak zero secrets or sensitive data.
- Break-glass paths define temporary rights, narrow scope, expiration, logging, and post-change review duties upfront.

**Verification:** Attempt self-approval, reuse approvals from other versions, call activation APIs directly, and use expired emergency rights.

Approvals must bind to immutable change content or digests. If content is edited post-approval, stale approval status cannot activate the modified version.

### CFG-07 — Consistent Activation and Instance Convergence

**Requirement:** Instances switch to new configuration generations only after all needed configs validate and prepare cleanly. Traffic-serving instances converge within the specified window.

**Acceptance Criteria in the Example:**

- Zero states where one business request mixes parts of old and new policies outside approved transition designs.
- Each instance publishes its effective configuration generation ID via permissioned monitoring channels.
- Within 5 minutes of orchestrator activation acceptance, all instances permitted to serve traffic run either the target version or a transition-plan-approved compatible version.
- Instances failing convergence drain from traffic per policy and emit alerts.
- Rules for in-flight requests, sessions, and caches are defined when changes affect them.

**Verification:** Update under traffic, slow one instance, fail preparation steps, and inspect per-instance outcomes.

Single-process atomicity does not mean cluster-wide simultaneous switching. If two generations coexist during rollouts, prove cross-service boundary compatibility. For permission revocations, never use rollout windows as an excuse to breach committed revocation deadlines.

### CFG-08 — Detecting and Handling Configuration Drift

**Requirement:** The system must detect runtime drift on in-scope security fields, comparing against both desired config and baseline.

**Acceptance Criteria in the Example:**

- For listed critical security fields, monitoring records an alert no later than 5 minutes after drift takes effect.
- Alerts identify instance, environment, field or rule ID, desired version, and observed version; zero secrets included.
- Never report overall "config compliant" if some instances remain unobserved.
- Uncollected states must appear as undetermined with remediation handling, never counted as passing.
- Policy-defined drift responses exist: block next release, drain instance, revert to approved version, or escalate to incident response by severity.

**Verification:** Inject intentional drift, measure latency from effective change to alert recording, and verify alert fields and configured responses.

Auto-reverting every drift can trigger loops or outages while root causes remain unresolved. Requirements must clarify when auto-remediation is permitted versus when accountable humans decide.

### CFG-09 — Protectable Evidence and Audit Logs

**Requirement:** Every configuration check and change must generate evidence bound to the release, baseline, and actual inspected target.

**Acceptance Criteria:**

- Evidence includes requirement ID, test ID, timestamp, environment, app build, config and baseline versions, outcome, and observed scope.
- Logs distinguish proposals, approvals, denials, successful activations, failed activations, and rollbacks.
- Principals authorized to change configs do not inherently gain rights to delete or edit evidence history.
- Log-shipping or evidence-recording failures are never silently dropped; indicators and policy behaviors trigger.
- Evidence read access and retention align with investigative, privacy, and system obligations.

**Verification:** Trace a change from proposal to runtime events; attempt history edits/deletes using unauthorized identities; simulate log-path outages.

Never promise "every logging failure halts the whole system" without analyzing availability impact. Sensitive admin actions may require durable event persistence prior to execution. Other business flows may use bounded durable buffers and alerts. Specifications must state capacity, buffer-full handling, data-loss behavior, and blocked-operation scope.

### CFG-10 — Rollbacks and Recovery Preserve Security Constraints

**Requirement:** Recovery mechanisms may activate only configuration versions still permitted for use and satisfying mandatory security constraints at recovery time.

**Acceptance Criteria in the Example:**

- Every release has at least one verified recovery option or an approved roll-forward plan when safe rollback is impossible.
- Reject restoring versions referencing revoked keys, banned modes, or policies failing mandatory protection levels.
- Rollbacks still validate schema, secret, and dependency compatibility.
- Recovery target is restoring business traffic passing health and minimum security checks within 10 minutes of rollback decision start, under published drill conditions.
- Evidence records decision, activation start, convergence, and recovered-service confirmation timestamps.

**Verification:** Drill with broken current version, valid old version, revoked old version, and unreachable config source.

"Having a config backup" does not prove recoverability. Verify backup reachability during incidents, activation permissions, secret retrieval, and compatibility with current system state.

## 7. Organizing Verification Across the Development Lifecycle

### 7.1. Placing Checkpoints at the Right Stages

~~~mermaid
flowchart TD
    A["Objectives and threat model"] --> B["CFG requirements and acceptance criteria"]
    B --> C["Baseline, schema, source contracts"]
    C --> D["Pre-merge checks"]
    D --> E["Artifact and deployment-plan checks"]
    E --> F["Effective-config checks before serving traffic"]
    F --> G["Runtime drift and change monitoring"]
    G --> H["Recovery drills and evidence updates"]
    H --> B
~~~

Checkpoints complement one another:

| Stage | Target Checked | Blocking Condition or Action | Evidence Limits |
| --- | --- | --- | --- |
| Design | Risks, config sources, permissions, failure behaviors | Reject design if major risks lack requirements | Does not prove real deployment |
| Merge | Schemas, baselines, sample configs, merge logic | Block rule-violating changes | Does not prove deploy-time values |
| Artifact build | Profiles, config refs, secret-fetch paths | Block wrong-environment or prohibited-data artifacts | Does not prove runtime state |
| Pre-traffic | Effective config, versions, readiness | Keep non-compliant instances out of traffic | Requires ongoing post-boot monitoring |
| Operations | Drift, admin rights, expirations, log paths | Alert, drain traffic, or handle incident per policy | Covers only observed instances and attributes |
| Recovery | Permitted versions, compatibility, recovery time | Reject unsafe versions | Results depend on drill conditions |

Never copy one check verbatim and assume every stage is covered. For instance, pipeline and runtime schema checks can share rules, yet runtime still must validate values after merging all sources.

### 7.2. Minimum Behavior-Based Test Matrix

| Test ID | Setup or Action | Expected Outcome | Link |
| --- | --- | --- | --- |
| T-CFG-01 | Read-only user calls config-update API | Rejected, state unchanged, matching event recorded | CFG-01 |
| T-CFG-02 | Pass string for boolean; duplicate keys; invalid timeout relation | Each rejected cleanly without partial apply | CFG-02 |
| T-CFG-03 | Enable debug via highest-precedence source | Blocked in production with exact violated rule reported | CFG-03, CFG-04 |
| T-CFG-04 | Load tampered bundle or previously valid revoked version | Both rejected; never rely solely on past run history | CFG-04 |
| T-CFG-05 | Config source disconnects; active version exceeds allowed lifetime | Transitions to specified state; never auto-weakens protections | CFG-04 |
| T-CFG-06 | Load dummy secret then fault dependency connection | In-scope outputs leak zero values; error behavior matches requirement | CFG-05 |
| T-CFG-07 | Edit content after approval obtained | Stale approval cannot activate modified content | CFG-06 |
| T-CFG-08 | Prevent one instance from receiving new config | Detected and removed from serving scope past threshold | CFG-07, CFG-08 |
| T-CFG-09 | Mutate effective value directly while leaving source file intact | Drift detected and alert logged within deadline | CFG-08 |
| T-CFG-10 | Disrupt log path during sensitive change | Enforces specified behavior; no silent trail loss | CFG-09 |
| T-CFG-11 | Roll back to version referencing revoked key | Version rejected; valid recovery path executes | CFG-10 |
| T-CFG-12 | Log in as tenant A admin and attempt editing tenant B config | Cannot read or write B's resources | CFG-01 |

Each row represents a behavior group needing independent test cases in implementation. Results must distinguish **PASS**, **FAIL**, **NOT_RUN**, and **INCONCLUSIVE**. Missing environments, missing observability, or broken dependencies never become PASS.

### 7.3. Measuring Metrics Under One Contract

Example of measuring drift-detection limits:

1. Introduce an authorized test-environment change and record `t0` when the change takes effect.
2. Record `t1` when the monitoring system actually logs the corresponding alert.
3. Compute `driftAlertLatency = t1 - t0`.
4. Verify the value does not exceed 5 minutes, with evidence matching the exact instance and exact drift.
5. Confirm time sources are comparable or use a single clock. If clock skew is uncontrolled, measurements lack reliability.

Do not measure from scan-job start because that skips wait time prior to the scan. Nor measure only event-push time from detector to monitoring, as that misses detection delay.

When specifying metrics, state whether using maximum caps or percentiles. Requirements saying "at most 5 minutes for all in-scope targets" cannot be proven solely via mean or p95 values meeting the threshold. Reports must state test conditions, trial counts, observed instances, and conclusion limits.

## 8. Two End-to-End Scenarios

### 8.1. Source File Correct Yet Effective Config Wrong

Suppose the production manifest sets `debug: false`. However, the platform lets a legacy environment variable override it to `true`.

If checking only the repository, pipelines report passing. If inspecting only post-incident, the system ran out of baseline for some window.

Verification workflows must cover:

1. **List load paths:** default files, bundles, env vars, startup flags, and runtime mutations.
2. **Define precedence:** record which source may override which field.
3. **Render effective config:** use exact app merge and type-conversion rules.
4. **Check invariants:** production always enforces `debug = false` regardless of input source.
5. **Check behavior:** bad configs fail before serving traffic; diagnostic info stays restricted per requirement.
6. **Monitor post-activation:** detect when alternate admin paths alter runtime state.

This scenario yields a design principle: security constraints must be evaluated after the final merge step and on all change paths affecting effective state.

If runtime config reports mask the `debug` value or omit whether that field was observed, evidence is insufficient to conclude. Masking must protect secrets while still permitting evaluation of non-sensitive invariants.

### 8.2. Secret Rotation and Application Rollback

Suppose config `cfg-prod-1042` uses a secret reference pointing to version `s17`. Operations rotates to `s18`, confirms instances connect cleanly, and revokes `s17`.

Later, an application bug forces a rollback. The old app build may fail to recover merely by restoring the exact old config.

Check:

- Does the old app build understand the current config schema?
- Is the reference an alias capable of pointing to the new version, or an immutable version ID?
- Do any instances still cache `s17`, and when does cache expire?
- Does the intended rollback config point to a revoked secret?
- If rollback is blocked, what is the roll-forward or compatible-config release plan?

Verification in a test environment can proceed as:

1. Run app version A with dummy secret version 17.
2. Activate version 18 per rotation workflow; confirm instances switch over.
3. Revoke version 17.
4. Deploy app version B and inject a failure per drill scenario.
5. Execute the planned recovery without restoring access to secret 17.
6. Confirm connectivity, secret-dependent features, config state, and recovery duration.
7. Verify logs and evidence contain zero dummy secret values.

Results must prove two separate things: service recovered and recovery upheld security constraints. One passing does not substitute for the other.

## 9. Designing Evidence Sufficient for Decisions

### 9.1. Illustrative Result Record

~~~yaml
requirementId: CFG-08
testId: T-CFG-09
riskIds:
  - R-04
environment: verification
applicationBuild: app-build-208
baselineVersion: security-baseline-7
desiredConfigVersion: cfg-verification-1042
observedInstances:
  - api-test-01
mutation:
  field: security.debug
  effectiveAt: "2026-01-12T10:00:00Z"
observation:
  alertRecordedAt: "2026-01-12T10:01:12Z"
  latencySeconds: 72
acceptance:
  maximumLatencySeconds: 300
result: PASS
evidenceRefs:
  - evidence://verification-run-42/config-observation
  - evidence://verification-run-42/alert-event
~~~

Identifiers and timestamps here are dummy data. Evidence URIs illustrate artifact referencing, not real resources.

This record proves one test case on one instance under recorded conditions. It is insufficient to claim all production instances always detect drift within 5 minutes. Broader claims need matching coverage plans and observation data.

### 9.2. What Must Evidence Protect?

A useful evidence package typically includes:

- Versioned requirement specifications and baselines.
- Sanitized inputs containing zero secrets.
- App, config, and environment identifiers.
- Test scenarios, expected outcomes, actual outcomes, and errors if any.
- References to matching change events, runtime states, and alerts.
- Executing person or system, execution time, and check scope.
- Exceptions or limits leaving conclusions incomplete.

Control read rights, write rights, and retention of evidence. Evidence holding infrastructure details or personal identifiers also needs classification and protection.

Digests can verify integrity of public or normalized non-secret configs. Never include secret values in public digests: low-entropy values can be guessed via brute-force digest comparisons.

Masking secrets prior to hashing proves integrity only of the masked portion under that rule. It does not prove actual secret values remained unchanged. For secrets, store non-sensitive version IDs per permitted access rather than exposing content fingerprints.

Digests also do not prove provenance or approval. Bind them to trusted channels, identities, and appropriate approval events.

### 9.3. Decision Rules

A release should be deemed compliant with configuration requirements only when:

1. All applicable requirements have verification results meeting acceptance criteria.
2. Results tie to exact release, baseline, config, and environment in decision scope.
3. Unrun or inconclusive cases are identified clearly and handled per release rules.
4. Active exceptions are approved with proper authority, with residual risk documented.
5. No mandatory conditions are violated and waived via a generic checkbox.

"Pass with exceptions" must be represented differently from "full compliance." Risk-acceptance approvals never convert failed tests into passing tests.

## 10. Managing Exceptions and Baseline Changes

Situations arise where requirements cannot be met immediately, such as a dependent system lacking support for a new auth mechanism. Manage exceptions as lifecycle-governed objects.

An exception needs:

| Item | Question It Must Answer |
| --- | --- |
| Affected requirement | Which exact criterion is unmet? |
| Scope | Which services, environments, tenants, and versions apply? |
| Residual risk | Which assets are exposed and through which scenarios? |
| Compensating controls | How is risk reduced, and how is it verified? |
| Accountable owners | Who owns the risk and who holds approval authority? |
| Validity | Start time, expiration, and early-termination triggers? |
| Remediation | Tasks, assignees, and completion milestones? |
| Evidence | Links to decisions and compensating-control checks? |

Never store exceptions as a system-wide `skipSecurityChecks: true` flag. Enforcement must restrict by exact requirement ID, scope, and expiration. Other checks must stay active.

Baseline updates also need impact assessment. If a previously allowed value becomes banned, identify affected configs, transition paths, completion deadlines, and retirement conditions for old versions. Never grandfather all existing configs merely because they are currently running.

Break-glass rights must stay separate from long-term exceptions. Ending an emergency session does not mean configs returned to safe states; inspect effective state, revoke temporary privileges, and complete post-change follow-up.

## 11. Common Specification Mistakes

| Practice or Phrasing | Verification Problem | How to Clarify |
| --- | --- | --- |
| "Configuration must be secure" | No pass criteria | State fields, constraints, scope, timing, and failure behavior |
| "Support change logging" | Could be disabled or skip APIs | State mandatory events and all change channels to cover |
| "All configs must be identical" | Ignores valid env/instance differences | Separate invariants, allowed differences, and transition rules |
| "Always use defaults on error" | Defaults may weaken protection or mix environments | Specify defaults and failure behaviors per parameter group |
| "Using secret store so passed" | Ignores read rights, caches, logs, and rotation | Check full secret lifecycle and emission paths |
| "Pipeline PASSED" | Fails to prove effective runtime state | Check before serving traffic and monitor runtime |
| "Roll back to previous version" | Previous version may be revoked or incompatible | Check usability conditions at recovery time |
| "No alerts means no drift" | Monitoring data may be lost | Separate compliant, drifted, and unobserved states |
| "Self-approve using another account" | Separating accounts may not separate duties | Identify real principals and independent approval rules |
| "PASS based on average" | Fails to prove committed max caps | Pick metrics and criteria matching exact requirement intent |

## 12. Applied Exercise

Suppose a service has three instances, an admin portal, and a remote configuration source. Config contains a tenant-check toggle, secret references, and security audit log targets.

Perform the following:

1. Pick three threat scenarios: unauthorized changes, inconsistent config convergence, and recovery to an unsafe version.
2. For each scenario, write a requirement with ID, scope, trigger, constraints, failure behavior, and accountable principal.
3. Each requirement needs at least one positive case, one rejection case, and one suitable dependency-fault case.
4. Design measurements for a 5-minute drift detection cap and 10-minute recovery cap, stating both timestamps for each metric.
5. Specify evidence to store without placing secrets in public inputs, logs, or reports.
6. Describe handling for an unobservable instance and a revoked rollback config version.

A satisfactory answer enables someone else to run verification and reach identical conclusions from the same evidence. If readers must guess "what does secure mean," "where does it apply," or "what happens on error," the requirement still needs sharpening.
