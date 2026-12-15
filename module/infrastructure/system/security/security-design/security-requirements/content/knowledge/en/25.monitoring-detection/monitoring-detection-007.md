# Alerting on configuration drift

## 1. Configuration drift is a signal requiring security context

Configuration drift is a divergence between observed configuration and a reference state or baseline under defined comparison rules. Drift can arise from manual changes, other tools, unconverged rollouts, managed-service updates, or out-of-band actions.

For example, a data store is required to forbid public reads, yet actual configuration gets changed to allow them. Because the service continues operating normally, uptime or latency metrics may report no issues.

A vague requirement:

> Alert when configuration changes.

A more verifiable specification:

> For security attributes in the catalog, the system must compare sufficiently fresh observations against the approved baseline applying to the exact resource. When divergence occurs outside permitted variance or valid exceptions, it must emit a prioritized alert with evidence, owner, and time bounds.

NIST SP 800-128 situates configuration management and monitoring within maintaining security and reducing system risk. See [NIST SP 800-128 — Guide for Security-Focused Configuration Management](https://csrc.nist.gov/pubs/sp/800/128/upd1/final).

In the security requirements module, the necessary chain is:

> Risk → baseline and policy → attribute scope → observation sources → evaluation logic → alert → triage or remediation → verification.

A drift alert does not prove a breach occurred. Nor does it grant authority to overwrite configurations or update baselines.

## 2. Distinguishing reference states

### 2.1. There is no single "source of truth" for every purpose

| Component | Role | Limitation |
|---|---|---|
| Security policy | Defines mandatory conditions or bounds | May cover fewer attributes than the full configuration |
| Approved baseline | Reference state for specific resources and times | Requires versioning, scoping, and acceptance rationale |
| Desired configuration in code | Describes target state deployment tools aim toward | May be unapproved or not yet applied |
| Tool state or inventory | Records resources and attributes known to the tool | May be stale, incomplete, or updated to unauthorized states |
| Observed API configuration | Snapshot at a defined source and timestamp | May lag, omit fields, or not reflect runtime behavior |
| Effective behavior | Actual access or impact across configuration layers | Requires appropriate sources or checks if required by goals |

Specify which components a comparison uses. "No diff in state" does not prove a resource complies with security policy.

### 2.2. Drift and policy violations are two distinct questions

A configuration may differ from a baseline while still meeting policy. For instance, changing replica counts within an allowed range may be accepted operational variance.

Conversely, baselines or deployment code might have been updated to an insecure state. Actual configuration matching that baseline can still violate policy.

Therefore, specifications should retain both checks when needed:

```text
Compare against baseline:
    does actual diverge from the applied reference state?

Evaluate policy:
    do actual and baseline satisfy mandatory security conditions?
```

If a baseline has valid exceptions, scope and expiration must be managed separately. Never auto-extend one exception to every similar resource.

### 2.3. Terraform state is an example needing accurate interpretation

HashiCorp documentation describes refresh-only runs to inspect or record discrepancies between state and real infrastructure; that operation does not change infrastructure back to desired configuration. See [HashiCorp — Manage resource drift](https://developer.hashicorp.com/terraform/tutorials/state/resource-drift).

A corollary for security requirements is that updating state to match actual does not approve that change. Never use the disappearance of a tool diff as sole proof that risk was resolved.

## 3. Identifying risks and attributes to monitor

### 3.1. Prioritize changes impacting controls

| Illustrative risk | Attributes or states to consider |
|---|---|
| R1: expanded data exposure | Public access, principal scope, network groups, or sharing conditions |
| R2: reduced data protection | Encryption policies, TLS settings, or key-usage permissions |
| R3: loss of observability | Disabling audits, changing log sinks, lowering collection levels, or removing sensors |
| R4: privilege escalation | Role bindings, policies, service identities, and administrative rights |
| R5: legitimizing divergence | Altering baselines, changing selectors, or adding unauthorized exceptions |
| R6: observation blind spots | Unreadable config, incomplete inventory, or stalled sources |
| R7: alerts or diffs leaking data | Secrets, connection strings, or config payloads sent to broad channels |
| R8: out-of-scope remediation impact | Auto-applying or rolling back when state shifted and consequences remain unassessed |

This table is a starting point. Projects must tie each group to assets, data types, impacts, and owners.

### 3.2. Monitored attributes must carry security meaning

Not every metadata change warrants a page. System-updated timestamps may serve no security goal, whereas a label governing data classification or policy scope may be critical.

Require an explicit list of attributes, types, normalization rules, and risk levels. Never use a rule ignoring all tags, annotations, or metadata if fields inside affect controls.

If goals require protecting effective access, a single flag may be insufficient. Inspect policy layers, resource relationships, and effective-evaluation sources matching the architecture.

### 3.3. Resource scope must not be trivially bypassed

A selector relying on tags editable by whoever changes configs creates a risk of resources vanishing from monitoring.

Require inventories or reconciliation detecting new resources, scope moves, owner changes, deletions, or recreations. Resource identities should include context and generation where needed to avoid confusing a new resource with a deleted one reusing the same name.

If a resource lacks a matching baseline, its state should be unevaluated or pending review per policy. Never default to compliant simply because no reference was found.

## 4. Baselines, versions, and exceptions

### 4.1. What does a baseline record need?

A baseline may need:

- Immutable ID and version or historical retrieval method.
- Resource type, environment, and applicable scope.
- Desired attributes, allowed ranges, and normalization rules.
- Effective time, owner, and approval reference.
- Links to mandatory policies and evaluator versions.
- Allowed exceptions, expiration conditions, and authorized approvers.

Permissions to edit baselines must be appropriately separated from permissions to modify resources and rules. If the same operation updates actual and promotes actual as the new baseline, the system can hide the exact drift it needs to detect.

A signature or Git history helps verify origin and changes within design bounds. It does not by itself prove baseline content is security-compliant.

### 4.2. Baseline selection rules must be deterministic

A resource may fall under organizational, service, and environmental baselines. Require explicit application and conflict-resolution rules rather than arbitrary file-read order or client-selected baselines.

For current-state evaluation, know which baseline is active at snapshot time. For investigating historical changes, you may need the baseline active when the change occurred.

Those two goals differ. Events must record the version and timestamp used for conclusions rather than comparing an old snapshot against a new baseline as if they shared the same point in time.

### 4.3. Exceptions and rollout windows

An approved change may require convergence time. Specifications must bound resources, attributes, values or allowed ranges, duration, and exit conditions.

Never use "under maintenance" to disable all security checks. For high-risk attributes, policy may require immediate alerts or dedicated exceptions instead of automatically inheriting general windows.

When exceptions expire, re-evaluate configurations. If data is insufficiently fresh, represent the unverifiable interval and require action; never keep claiming compliance.

## 5. Observation sources and detection methods

### 5.1. Combining change events with snapshots

| Mechanism | Strengths | Points to verify |
|---|---|---|
| Change events | Early reaction and tracks who invoked the operation | Events may only describe requests, arrive late, or be incomplete |
| Periodic scans | Reconciles current state; catches changes lacking events | Blind gaps between scans |
| IaC or controller comparisons | Provides desired-state context | Attribute and resource coverage depends on tools |
| Probes or effective checks | Tests actual behavior or access per target | Requires safety, permissions, limits, and result interpretation |

AWS Config exemplifies change-triggered, periodic, or hybrid rules with scopes defining evaluated resources. See [AWS Config — Components of a Rule](https://docs.aws.amazon.com/config/latest/developerguide/evaluate-config_components.html).

A product supporting these mechanisms does not guarantee latency or coverage for a specific application. Verify actual resource types, fields, regions, and source configs.

### 5.2. Change audits and actual state do not replace each other

A recorded successful config modification request may still require later reconciliation against actual state. A controller sending desired state also does not prove runtime adopted it.

Audits help locate principals, operations, timestamps, and references. Identities in audits may be workloads or automated accounts, not identifying specific individuals without valid delegation links.

Kubernetes distinguishes audit levels like Metadata, Request, and RequestResponse, differing in body detail. See [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/). When selecting sources, collect sufficient metadata for investigation without dumping full bodies that might carry secrets.

### 5.3. Unreadable differs from no drift

Timeouts, missing permissions, unsupported resource types, hidden fields, and overly stale snapshots need appropriate statuses.

Internal statuses such as `MATCH`, `DRIFT`, `POLICY_VIOLATION`, `UNKNOWN`, `STALE`, or `PENDING_TRANSITION` may be used. These are illustrative choices; specific providers may name them differently.

Missing resources also need interpretation: validly deleted, deleted out-of-band, wrong account, wrong region, or collector lacking permission. An empty result is not proof of compliance.

## 6. Normalization, comparison, and baseline example

### 6.1. Semantic comparison

Textual diffs can suffer noise from field order, formatting, or default values. Normalize by defined data types and semantics.

For example:

- Unordered sets may be sorted only when contracts genuinely treat them as sets.
- Never sort firewall rule lists if order governs decisions.
- Missing values, null, defaults, and unobserved values must be distinguished.
- Protocol versions or levels require typed comparisons rather than arbitrary string sorting.
- Provider-computed fields may be ignored only after assessing impact.

Normalization must not strip security information just to cut diff volume. Comparison logic needs versioning and dedicated tests.

### 6.2. Synthetic baseline

```yaml
baselineId: restricted-export-store
baselineVersion: 3
resourceClass: export-storage
environment: production
effectivePolicyRef: export-data-policy-example-4
properties:
  permitPublicRead: false
  auditEnabled: true
  requireEncryptedStorage: true
allowedVariance:
  capacityClass:
    - standard
    - expanded
```

This is a normalized model for learning, not property names used directly by a specific cloud service.

Suppose a sufficiently fresh snapshot shows `permitPublicRead: true`. The detector must identify the scoped baseline, attribute observability, and active exceptions, then emit a result for that property.

If `capacityClass` changes from `standard` to `expanded` within the permitted set, there is not necessarily security drift under this contract. Yet changing `auditEnabled` must not be skipped in the same group just because it happened during a rollout.

### 6.3. Illustrative evaluation flow

```text
Identify resource and generation
    → fetch baseline and policy matching scope, version, and time
    → verify snapshot is fresh and has required fields
    → normalize under controlled schema
    → compare attributes and check policy
    → reconcile allowed variance, approvals, and exceptions
    → record result, evidence, and certainty level
    → update finding and alert state per policy
```

If the baseline changes mid-evaluation, preserve version relationships or rerun per contract. Never mix results across two baselines without surfacing it.

## 7. Designing findings and alerts so operators understand divergence

### 7.1. Minimum evidence

A finding should identify:

- Resource, generation, environment, and organizational scope.
- Baseline, policy, and rule versions used for evaluation.
- Divergent attribute, expected condition, and observed value within permitted data bounds.
- Source, snapshot version, and observation time.
- Reconciled exceptions or approvals with their statuses.
- Impact level, certainty, and unknowns.
- Owner, runbook, and reference to access-restricted evidence.

Never assign an actor from snapshot-only sources. Knowing actual diverged without knowing who caused it is a valid result to express accurately.

### 7.2. Synthetic finding example

```json
{
  "schemaVersion": 1,
  "findingId": "finding-example-207",
  "observationId": "observation-example-31",
  "ruleId": "EXPORT_STORE_PUBLIC_READ",
  "ruleVersion": 2,
  "resourceRef": "resource-example-17",
  "resourceGeneration": "generation-example-2",
  "environment": "production",
  "tenantRef": "tenant-example-a",
  "baselineId": "restricted-export-store",
  "baselineVersion": 3,
  "policyRef": "export-data-policy-example-4",
  "observedAt": "2026-11-27T08:00:00Z",
  "observedConfigVersion": "config-example-9",
  "fieldRef": "/permitPublicRead",
  "expected": false,
  "observed": true,
  "evaluation": "DRIFT",
  "exceptionStatus": "NO_VALID_EXCEPTION",
  "severity": "HIGH",
  "changeActorRef": null,
  "attributionStatus": "UNKNOWN",
  "ownerRef": "team-example-data-platform",
  "runbookRef": "DRIFT-EXPORT-01"
}
```

All values are synthetic. Two booleans are deemed safe to display in this example; never apply raw before/after logging to secrets or sensitive data.

The finding describes a configuration divergence. It does not assert who caused it or whether data was downloaded without authorization. Those conclusions require separate evidence.

### 7.3. Lifecycle and closure

States may include newly detected, triaging, accepted temporary drift, remediating, verified restored, or insufficient data.

Acknowledging or muting alters only notification workflows; it does not fix actual state. An operator taking ownership also does not mean the finding is resolved.

Close as "restored" only upon sufficiently fresh observations verifying compliance with active baselines and policies. If closed because the baseline was validly changed or risk accepted, record rationale and references—never log it as if actual reverted on its own.

### 7.4. Deduplication, flapping, and new alerts

Correlation keys can combine resource, generation, rule, baseline version, and drift type. Each observation still needs its own ID or timestamp to track progression.

Grouping multiple diffs into one incident can reduce noise, but must not hide a newly diverged security attribute. Update scope, timestamps, and priorities per rule.

Debouncing or requiring multiple reads suits transient attributes. For high-risk attributes, policy may demand immediate reaction from one trusted observation; do not enforce two-scan delays on every drift type.

Transient drift that self-reverted may still require investigating duration and cause. Never erase trails simply because current state matches again.

## 8. Latency, freshness, and observation limits

### 8.1. Measure from source and alert intake point

Separate milestones:

```text
Change recorded at source
    → change signal collected
    → sufficiently fresh actual retrieved
    → evaluation completed
    → finding or alert created
    → on-call channel acknowledges receipt
```

Measuring only from when the detector holds snapshots hides slow event delivery and config-fetch delays. End-to-end requirements must start from an evidenced milestone.

When exact change time is unknown, only last-matched and first-diverged times may exist. Reports must preserve that uncertainty interval rather than setting drift start time to the scan execution timestamp.

### 8.2. Periodic scans have blind gaps

For example, a project sets:

- Maximum interval between two scan cycle starts is 5 minutes, including accepted jitter.
- Fetching configs for all in-scope resources completes within at most 2 minutes of the cycle.
- Evaluation and alert delivery take at most 1 minute once valid data is present.

Under these conditions, persistent observable drift has an alerting bound of 8 minutes if it happens right after the previous read. This is an example bound and must be tested against specific inventories, quotas, and loads.

A change occurring and reverting completely between two reads may not appear in snapshots. Covering that needs change-event sources or other appropriate evidence; polling alone cannot promise it.

### 8.3. Events do not eliminate actual-state lag

Sources may emit events before read APIs reflect the new state. Conversely, actual may change before events arrive.

Define convergence wait limits, retry reads, and conclusion rules. An uncompleted config-change request event should not be interpreted as actual having definitely drifted.

If resources are read at different times, do not call the inventory-wide output an atomic snapshot if the system provides no such guarantee.

### 8.4. Stale data must not auto-close alerts

Each observation requires freshness metadata per source contract. Collector response-receipt timestamps do not prove every inner field was freshly updated.

If a source becomes unreadable, retain the last observation history while marking current state undetermined or stale. Never use "no new diffs" as proof of restoration.

Expired exceptions also need sufficiently fresh data for re-evaluation. Without it, create actionable work regarding exception expiry and verification capability rather than asserting current state is better or worse than existing evidence.

## 9. Triage and remediation without losing control

### 9.1. Questions operators must answer

Before modifying resources, verify:

- Do the baseline and policy match the exact resource, time, and environment?
- Is the snapshot fresh, complete in fields, and from the right source?
- Does the diff have security meaning or merely representational differences?
- Is there an active valid change or exception?
- Are there signs baselines, scopes, or collectors were altered to hide drift?
- To what extent is the change actor known?
- Could remediation disrupt running data, connections, or tasks?

Runbooks need stop conditions and escalations when evidence is insufficient. Never tell operators to blindly apply a broad plan just to clear alerts.

### 9.2. Updating baselines vs. restoring actual are separate decisions

If actual is unauthorized, remediation may require restoring via an approved change. If the old baseline is obsolete, updating the baseline may follow governance processes. Both require policy and impact evaluation.

Never auto-accept new actual simply because a tool suggests updating state. Nor assume every drift requires immediate rollback; valid emergency changes may need separate runbook branches.

Finding histories must keep rationale, decision makers, and references. Updating a baseline must not rewrite past evidence as "no drift ever occurred."

### 9.3. Automated remediation needs a separate contract

Auto-remediation requires least privilege, allowlisted resources and attributes, preconditions, rate limits, and loop-breakers.

Before writing, verify actual or version still matches the plan. If the resource changed further, stop or re-evaluate per policy to avoid overwriting a newer valid change.

Version checks or conditional writes can be used if supported by the platform. A successful write call is not enough; post-remediation observation is needed to confirm effect.

Deleting or recreating resources has different impacts from modifying one attribute. A drift alert does not authorize those actions.

## 10. Protecting detectors and configuration data

### 10.1. Do not turn diffs into secret stores

Snapshots or plans can contain passwords, tokens, connection strings, and sensitive config values. Never send full diffs to shared pagers, chat, or tickets.

For sensitive fields, record only that a change occurred, control type, version, or authorized reference. Never treat hashes of small-domain secrets as inherently safe or anonymous.

Sanitize before logging or shipping to collectors. Masking only in the UI leaves raw copies inside buffers, indexes, or external service providers.

User-controlled resource names, tags, and annotations also need length limits and encoding to avoid injecting fake lines or markup into investigation tools.

### 10.2. Restricting permissions of sources and tools

Collectors should only hold read permissions needed for configs. If remediation components exist, separate evaluation permissions from modification permissions by design.

Baseline stores, rule engines, exception stores, and selectors are also assets to protect. Altering them can blind detection while actual remains unfixed.

Detail viewing permissions must be scoped by organization, asset, and responsibility. References or finding IDs do not replace authorization.

### 10.3. Monitoring drift observability itself

Track last scan time, expected vs. read resource counts, permission errors, quotas, schema errors, backlogs, and unreadable baselines.

A live collector does not prove it reads all accounts, regions, or namespaces. Reconcile inventories and resources leaving scope.

Health notification paths should be evaluated to avoid sharing a single point of failure with monitored sources. If all notifications depend on a disabled source, source loss may be hidden.

When observability degrades, dashboards must reflect affected scope. Never preserve old "compliant" labels indefinitely.

## 11. Example of measurable requirements and acceptance matrix

### 11.1. Context and illustrative thresholds

Suppose a service monitors security attributes of export stores in production. The project chooses:

- Every mandatory resource has an owner, baseline, and versioned policy.
- Change events work alongside periodic scans under verified source conditions.
- For changes where sources supply events and actual under defined conditions, create and deliver high-risk alerts within 180 seconds from verified change milestone.
- Periodic scan path follows Section 8.2 cadence, read time, and processing—yielding an 8-minute alert bound for persistent, observable drift.
- Snapshots older than 10 minutes cannot serve as proof of current compliance.
- Upon losing verification capability or exceeding freshness limits, emit health signals within at most 2 minutes from when the condition is determined.
- Example exceptions have a 24-hour maximum TTL and apply only to permitted items; re-evaluation starts within 5 minutes of expiration.
- Finding metadata retained for 90 days; snapshots or supplemental evidence have separate schemas, permissions, and retention.
- No automated remediation outside actions with explicit policies and permissions.

**Numbers are illustrative assumptions, not default deadlines from NIST, Terraform, AWS Config, or Kubernetes.** If sources or quotas cannot meet them, adjust architecture or contracts rather than keeping unverifiable commitments.

The 180-second target does not apply to every resource type solely because events are used. Polling bounds also do not cover short-lived changes occurring entirely between two observations.

### 11.2. Risk, requirement, and evidence matrix

| ID | Risk | Specific requirement | Acceptance evidence |
|---|---|---|---|
| CD-01 | R1–R6 | Inventory tracks exact resources, generations, scopes, owners, and baselines | Creating, changing scope tags, transferring owners, and recreating with same name never silently drops resources |
| CD-02 | R5 | Baselines are versioned, approved, and applied deterministically; edits are protected | Users allowed only to change actual cannot self-approve baselines; decision history and active times are traceable |
| CD-03 | R1, R2, R4 | Drift comparisons and policy checks align with selected goals | Actual matching a non-compliant baseline is still caught by policy rules |
| CD-04 | R1–R4 | Semantic normalization ignores only approved attributes | Reordering equivalent sets causes no noise; reordering meaningful firewall rules is not normalized away |
| CD-05 | R6 | Events and polling have separate scopes, latencies, and reconciliation | Controlled drop of an event while maintaining drift: scan path detects within defined bound |
| CD-06 | R1–R4 | High-risk drift from qualifying sources alerts within 180 seconds | Measured from verified change milestone to channel receipt, including collection and actual fetch |
| CD-07 | R6 | Unreadable configs or snapshots older than 10 minutes never yield MATCH | Read-permission loss, timeouts, and missing fields produce UNKNOWN or STALE; open findings do not auto-close |
| CD-08 | R5 | Exceptions match resource, attribute, value, and TTL; expiry triggers re-evaluation | Wrong-scope exceptions do not apply; past 24 hours no longer muted by stale flags |
| CD-09 | R1–R4 | Deduplication and finding lifecycle preserve significant changes | Duplicate events cause no storms; newly drifted attributes or post-closure recurrences still follow policy |
| CD-10 | R7 | Diffs and alerts omit secrets; evidence access is scoped | Synthetic secrets never appear raw in unauthorized sinks; cross-tenant users cannot open findings |
| CD-11 | R8 | Remediation checks pre-state and verifies post-state with bounded permissions | Actual version change before remediation halts or re-evaluates; API success before actual converges does not close finding |
| CD-12 | R5, R6 | Rules, baselines, exceptions, and source health have audits and owners | Disabling sources or altering selectors leaves audit trails and health signals; dashboards drop stale compliant states |

Tests must observe actual, baseline, evaluation outcomes, and intake channels. One log line saying "detected" does not prove alerts reached the right owner or comparisons used the right scope.

### 11.3. Acceptance criteria for security drift

```gherkin
Given resource P belongs to baseline B version 3
And permitPublicRead is required to be false
And no valid exception exists for this attribute
When a trusted source verifies actual has permitPublicRead equal to true
Then the system creates a finding bound to P, resource generation, B, and rule version
And the alert specifies the divergent attribute and observation scope
And does not assign an actor without identity evidence
And does not auto-grant remediation authority outside policy
```

### 11.4. Acceptance criteria for lost observation data

```gherkin
Given an open drift finding whose last observation showed divergence
When the collector loses permission to read actual
Then current state shows UNKNOWN or STALE per contract
And the finding is not closed as restored
And a health signal triggers for the affected scope
And empty results are not treated as compliant
```

### 11.5. Acceptance criteria for expired exceptions

```gherkin
Given an approved exception for the exact resource and attribute
When the exception expires
Then the system initiates re-evaluation within 5 minutes per example
And bases conclusions only on sufficiently fresh data
And if actual still diverges with no valid exception, creates or updates an alert
And if verification is impossible, reports insufficient-evidence status
```

These snippets are criteria for building project tests, not statements that a live system passed them.

## 12. Verification and lifecycle improvement

### 12.1. Test suites must cover both right and wrong contexts

Include out-of-band changes, legitimate rollouts, permitted variance, wrong-scope exceptions, expired exceptions, mismatched baseline versions, and resources lacking baselines.

Semantic cases include field order, equivalent sets, ordered lists, nulls, defaults, unobserved fields, and sensitive value edits.

Pipeline cases include duplicate events, late arrival, out-of-order events, dropped events, permission errors, stale snapshots, slow scans, quotas, and resources leaving selectors.

Generating one clean diff in a dev tool does not verify the full pipeline. Test end-to-end from actual or change sources through on-call channels and triage in planned safe environments.

### 12.2. Tracking noise, misses, and recovery capability

Review noisy findings caused by normalization, inaccurate baselines, or missing rollout conditions. Do not simply raise debounce timers to hide difficult alerts.

When a missed change is discovered, determine whether it was out of scope, lacked sources, had a rule bug, or arrived too late. Outcomes must update coverage and related requirements.

Repeated self-remediation may indicate a controller conflicting with manual edits. Preserve evidence of drift-and-restore cycles rather than reporting only final state.

### 12.3. Baselines and detectors must follow product changes

Changing providers, APIs, schemas, or deployment methods can alter field meanings and defaults. Changing data classifications or tenant scopes can also alter priorities.

Version control rules, normalizers, baselines, and exceptions; run regression tests before expanding. Tool migrations must never wipe finding histories or sever links to past decisions.

### 12.4. Specification statements needing clarification

| Vague statement | What must be added |
|---|---|
| "Alert when config changes" | Attributes, baseline, policy, sources, and security impact |
| "Git is the source of truth" | Approval state, effective time, actual state, and policy checks |
| "State synced so drift is gone" | Which comparison passed and whether actual was remediated |
| "Ignore metadata" | Specific permitted fields, selector impact, and controls |
| "Scan every 5 minutes" | Start cadence, read time, load, quotas, freshness, and alert intake point |
| "No diff means compliant" | Sufficiently fresh data, complete fields, successful read, and right baseline |
| "Mute during maintenance" | Scope, attributes, duration, and high-risk policy |
| "Auto-fix all drift" | Permissions, preconditions, impact, limits, and post-verification |

A configuration drift alerting specification must connect **approved baseline → sufficiently trusted actual → semantic comparison → bounded exceptions → scoped alerting → authorized handling → verification and history**. This chain catches security-meaningful divergence without legitimizing bad configs or losing control during remediation.
