# Managing Ownership, Review Processes, and Change Approvals

In declarative systems, a small edit in a specification can cause an engine to scan far more data, alter query results, trigger a different set of rules, or cause a controller to create and modify resources. Therefore, change management must clearly answer three questions: **who owns the specification, who has authority to review it, and who can approve it to take effect**.

Ownership is more than the name of whoever wrote the file. A single specification can touch business rules, data schemas, DSLs, access permissions, operations, and controller-managed resources simultaneously. Business experts can confirm correctness of outcomes; schema owners can assess compatibility; operations engineers can evaluate load and recoverability; security reviewers can inspect permissions and trust boundaries.

A sound process binds accountability to explicit scopes, records why changes happen, routes reviews to the right specialists, automates verifiable checks, and captures approval decisions. Subsequent deployments must have observability, error handling, and controlled rollback or remediation plans.

This lesson applies to SQL and query DSLs, rule engines, constraint models, Java-based configurations, schemas, data pipelines, and desired-state controllers. Its goal is establishing a traceable, testable, and accountable change lifecycle.

## 1. Why Do Declarative Systems Need Change Management?

Declarative specifications are usually shorter than the implementations engines generate from them. A single configuration line or predicate can impact many components.

Example:

~~~yaml
policy:
  eligibleOrders:
    where:
      status: PAID
      customerActive: true
    maximumAgeDays: 30
~~~

Changing `maximumAgeDays` from `30` to `365` can:

- Enlarge the set of eligible orders.
- Increase the number of database rows scanned.
- Grow pipeline state sizes.
- Alter report counts and totals.
- Create extra work for downstream consumers.
- Change business decisions or retention obligations.

Consequently, a syntactically valid edit does not prove the change is safe.

### 1.1. One Change Can Have Multiple Kinds of Impact

| Impact Area | Questions to Answer |
|---|---|
| Business | Do the new results satisfy policy? |
| Data | Do schemas, nullability, cardinality, or retention change? |
| Execution | Do query plans, solver search, or pipeline costs change? |
| Security | Do read/write permissions or trust boundaries change? |
| Operations | Are latency, throughput, recovery, or availability affected? |
| Integration | Do consumers, APIs, or other resources remain compatible? |
| Compliance | Are audits, retention, or sensitive data exposure altered? |

### 1.2. Valid Syntax Does Not Mean Right Semantics

A YAML manifest can parse cleanly while targeting the wrong namespace. A SQL query can run cleanly while omitting a tenant predicate. A rule can type-check while expressing the wrong business condition. A DSL compiler can generate a valid plan that alters execution order.

Reviews must examine meaning and impact, never stopping at syntax validation.

## 2. Distinguishing Types of Ownership

A single component may have multiple kinds of owners. Do not collapse all of them into one role.

| Scope | Primary Responsibility | Examples |
|---|---|---|
| Product/domain owner | Confirms business goals and rules | Order eligibility conditions |
| Specification owner | Maintains DSLs, queries, rules, or manifests | Policy files, query definitions |
| Schema/API owner | Manages data contracts and compatibility | Event schemas, table schemas |
| Platform/runtime owner | Manages engines and execution mechanisms | Query runtimes, solvers, controllers |
| Security owner | Reviews permissions and trust boundaries | Tenant isolation, secret access |
| Data owner/steward | Data quality, classification, and usage | Data products, retention |
| Service/resource owner | Accountable for operating components | Databases, topics, deployments |
| Change approver | Holds approval authority per policy | Designated maintainers or reviewers |

In small teams, one person may wear several hats, yet the responsibilities remain distinct. For high-risk changes, proposers should not perform all reviews and approvals themselves.

### 2.1. Owners Are Accountable, Not Sole Gatekeepers of Every Decision

Owners ensure someone maintains the component, answers questions, and resolves issues. Owners can bring in reviewers from other teams whenever changes cross specialty boundaries.

For example, the Order team owns the order eligibility policy, yet a change reading additional columns from `Customer` requires schema/data owner review. A change granting new read access requires security review.

### 2.2. Distinguishing Owners from Operators

Owners decide or bear accountability for a component's design and behavior. Operators deploy, monitor, and manage runtime operations under delegated authority. Both roles may belong to the same team without automatically being identical.

### 2.3. Accountability Needs Backups

If only one individual knows how to approve or recover a specification, the organization has a single point of failure. Every critical area needs a primary owner, a backup owner, and an escalation path.

## 3. Defining Ownership with Clear Boundaries

Attach ownership to identifiable units: directories, packages, services, schemas, topics, policy namespaces, or resource groups.

Example `CODEOWNERS`:

~~~text
/content/knowledge/policies/orders/   @team-order-domain
/schemas/orders/                      @team-data-platform
/infrastructure/production/           @team-platform-ops
/security/policies/                   @team-security
~~~

This illustrates a repository convention. Exact syntax and enforcement depend on the source-control platform.

### 3.1. CODEOWNERS Alone Does Not Enforce Approval

A `CODEOWNERS` file can suggest reviewers or record who is accountable. To require reviews, the repository must enable branch protection or equivalent gates: requiring code owner approval, blocking merges when checks fail, and restricting bypass permissions.

Never assume merely listing a team in a file creates an approval gate.

### 3.2. Ownership Map

For systems with diverse specifications, maintain an ownership catalog:

| Component | Owner | Backup | Required Reviewers |
|---|---|---|---|
| Order eligibility policy | Order domain | Order platform | Domain, data |
| Customer event schema | Data platform | Integration team | Producer, consumer |
| Query execution config | Database platform | SRE | DBA, service owner |
| Tenant access policy | Security | Platform security | Security, domain |
| Deployment manifest | Service team | Platform ops | Service, operations |

The catalog should specify how to contact owners, where sources of truth live, and escalation procedures. Keep it updated as teams and services evolve.

### 3.3. Ownership by Component, Not by Most Recent Editor

Whoever last touched a file does not automatically become its owner. Ownership reflects organizational decisions and operational accountability. When maintainers change, update ownership records through an audited process.

## 4. Ownership in Desired-State Systems

In desired-state systems, distinguish:

- Who owns the source manifest.
- Who has permission to edit the desired spec.
- Which controller owns `status` or system-generated fields.
- Which operators or platform teams own cluster-level policies.
- Which configuration fields users own.
- Which admission policies can reject or mutate resources.

For example, a `Deployment` may contain fields declared by an application team alongside fields managed by a platform controller. If two controllers write the same field, drift or reconciliation loops can occur.

### 4.1. Field Ownership

A resource should define which actor manages each group of fields. Controllers should modify only fields they own or have explicit delegation for.

If the engine supports managed fields or server-side apply, field-manager metadata helps detect conflicts. Technical metadata does not replace organizational ownership decisions.

### 4.2. Source of Truth

Identify which store is authoritative:

- Git manifests.
- Policy registries.
- Database configuration tables.
- API resources.
- Controller-generated state.

If multiple editable copies exist, define which wins and how synchronization works. Never allow manual runtime edits to be silently overwritten without leaving an audit trail.

### 4.3. Generated Files

Artifacts generated by schema or DSL compilers should have clear provenance. Directly editing generated outputs risks being overwritten on the next build or creating irreproducible diffs.

Reviews should focus on the source of truth and verify matching generated artifacts. If repositories require committing generated artifacts, verify they match both sources and generator versions.

## 5. Roles: Proposal, Review, Approval, and Deployment

A workflow can separate responsibilities as follows:

~~~text
Requester / Author
       |
       v
Owner checks scope and completeness
       |
       v
Domain + technical + security review
       |
       v
Automated validation gates
       |
       v
Authorized approver
       |
       v
Staged deployment
       |
       v
Monitoring and audit
       |
       v
Close change or rollback/remediate
~~~

Roles:

- **Requester:** states the problem, requirement, and desired impact.
- **Author:** prepares changes, tests, and documentation.
- **Owner:** confirms scope and ensures the right reviewers participate.
- **Reviewer:** evaluates a specific area of expertise.
- **Approver:** grants consent under defined authority.
- **Operator/releaser:** executes deployment following the process.
- **Incident owner:** coordinates response if the change causes an outage.

One person may fill multiple roles on small changes. High-risk changes require separating roles to minimize conflicts of interest and mistakes.

## 6. Classifying Change Risk Levels

Not every change needs the same number of review rounds. Risk classification matches controls to impact.

| Level | Examples | Typical Reviews/Gates |
|---|---|---|
| Low | Documentation edits, comments, formatting | Owner review or automated checks |
| Medium | Adding a non-contract-breaking filter | Domain owner, tests, and plan review |
| High | Changing schemas, semantics, query scopes, or resource permissions | Domain, data/platform, security where relevant; rollout plan |
| Very high | Production permission changes, breaking migrations, data deletion | Multiple independent approvers, migration/recovery plan, change window, and audit |

Risk assessment considers blast radius, recoverability, data sensitivity, irreversibility, and dependent system counts—never diff line count alone.

### 6.1. Small File Diffs Can Have Huge Blast Radii

Changing a predicate from `AND` to `OR` can drastically expand a dataset. Changing one selector in a manifest can target many resources. Changing one schema default can affect every producer and consumer.

Evaluate semantics and scope rather than using diff size as a proxy for risk.

### 6.2. Emergency Changes

Emergency changes may follow a streamlined path to restore service, yet still require an accountable owner, recorded rationale, scope, and actions taken. Once stable, complete retroactive reviews and follow-ups per policy.

## 7. Requirements for a Good Change Proposal

A change proposal should help reviewers understand what will change and why.

Minimal contents:

1. Current problem or target objective.
2. Owners and impacted services/components.
3. Current specification and proposed specification.
4. Expected semantics, including nulls, ordering, defaults, and side effects where applicable.
5. Dependent consumers or resources.
6. Data, performance, security, and operational impacts.
7. Tests run and outcomes.
8. Plan previews or diffs if supported by the engine.
9. Rollout and observability approach.
10. Rollback or forward-fix plan.
11. Migration and compatibility windows.
12. Required reviewers/approvers.

### 7.1. Describing Behavior Before and After

Example:

- Before: query fetches paid orders within 30 days.
- After: query fetches paid orders within 90 days.
- Impact: increases scanned rows and changes periodic revenue reports.
- Controls: benchmark on representative data, inspect plan, and verify per-tenant access permissions.

This framing keeps reviewers focused on real consequences.

### 7.2. State Unknowns Explicitly

If cardinality has not been measured, consumer compatibility is unconfirmed, or safe rollback does not exist, state it clearly. Never present assumptions as guarantees.

## 8. Multi-Layer Review Process

A declarative change may require several review perspectives. Each reviewer focuses on their domain.

### 8.1. Domain Review

Verify:

- Does the new rule match business policy?
- Are any edge cases missed?
- Is rule priority right?
- Do defaults alter behavior?
- What happens if outputs are wrong or missing?

### 8.2. Data/Schema Review

Verify:

- Fields, types, nullability, and defaults.
- Event identity and versions.
- Producer/consumer compatibility.
- Backfill and retention.
- Data lineage and ownership.
- Does migration preserve data?

### 8.3. Runtime/Performance Review

Verify:

- Do logical/physical plans change?
- Are access paths or indexes still appropriate?
- Can cardinalities and state sizes grow?
- Do solver branching or pipeline fan-outs increase?
- Are retries, checkpoints, memory, and network sufficient?
- Are benchmarks or plan comparisons included?

### 8.4. Security Review

Verify:

- Query scope and tenant boundaries.
- Data classification.
- Secrets and credentials.
- Service account permissions.
- Function/capability allowlists.
- Audits and retention.
- Are privileges or trust boundaries expanded?

### 8.5. Operations Review

Verify:

- Monitoring and alerts.
- Rollout strategy.
- Recovery/rollback.
- Capacity and rate limits.
- Maintenance windows.
- Runbooks and escalation.
- Can the change be identified quickly in production?

### 8.6. Reviews Must Leave Explicit Statuses

Reviewers should record explicit statuses: approved, changes requested, or comments requiring resolution. An emoji reaction or off-system chat message must not replace recorded approvals when policies require an audit trail.

## 9. Approval and Separation of Duties

Approval confirms the change passed policy-required controls. It does not prove absolute absence of bugs.

### 9.1. Scoped Approval Authority

Someone qualified to approve domain logic may lack authority to approve production security policies. Define approver groups per resource category or risk tier.

### 9.2. Separating Author and Approver

For sensitive changes, require at least one reviewer independent of the author. For production permissions, breaking schema migrations, or irreversible data edits, require two approvers representing distinct responsibilities.

### 9.3. Bind Approvals to Reviewed Revisions

If an author edits content after approval, prior approvals may be invalidated. Change-management systems should dismiss stale approvals when new commits alter reviewed content, or bind approvals to specific digests/versions.

### 9.4. Never Bypass Controls Without Justification

Bypass privileges should be restricted to designated roles and audited. If used during an incident, record who bypassed, when, why, and the post-incident follow-up.

## 10. Branch Protection and Change Gates

A repository can enforce rules such as:

- Mandatory pull requests.
- Required code owner reviews.
- Minimum approval counts.
- Required passing CI checks.
- Blocking force pushes or direct pushes to protected branches.
- Blocking merges while review conversations remain unresolved.
- Signed commits or verified identities where policy requires.
- Restricted admin bypass permissions.

Exact settings depend on the platform. The objective is preventing critical changes from landing in release branches through unilateral out-of-band actions.

### 10.1. CODEOWNERS and Branch Rules Must Align

If `CODEOWNERS` names teams while branch protection does not require code owner approvals, reviews remain advisory only. Conversely, assigning the wrong team as required reviewers produces rubber-stamp approvals.

Periodically audit ownership maps, team memberships, and branch policies.

### 10.2. Approval Does Not Replace CI

Reviewers cannot manually verify every input permutation or schema combination. Automated validation provides repeatable deterministic checks.

### 10.3. Passing CI Does Not Replace Business Review

CI can prove files are valid, tests pass, and plans build. It cannot know whether a change complies with business policy or should broaden data exposure.

## 11. Automated Validation for Declarative Artifacts

Depending on the specification type, CI pipelines can include:

1. Parsing and linting.
2. Schema validation.
3. Type checking and name resolution.
4. Static policy/security checks.
5. Unit and integration tests.
6. Compatibility checks.
7. Logical/physical plan generation.
8. Plan diffs and cost thresholds.
9. Performance benchmarks.
10. Desired-state diffs/previews.
11. Package/signature/provenance verification.

### 11.1. Syntax and Schema Validation

Verify YAML/JSON/DSL files parse and conform to schemas. Catch typos, unsupported fields, wrong types, and incompatible versions.

### 11.2. Semantic Validation

Check business conditions, invariants, nullability, ranges, duplicate rules, unresolved symbols, and access permissions. A schema-valid file can still be semantically broken.

### 11.3. Plan Previews

If the engine supports `EXPLAIN` or dry-runs, generate before/after plans. Note that plan previews do not always predict exact runtime behavior when live data, statistics, or environments differ.

### 11.4. Cost Guards

Set warning thresholds for estimated rows, state size, memory, or fan-out. Avoid using a single uncalibrated cost number as a hard gate; combine plan reviews with benchmarks on representative data.

### 11.5. Policy-as-Code

Certain rules can be checked automatically:

- No overly broad permission wildcards.
- No raw SQL fragments injected from inputs.
- No public resources outside policy.
- No missing mandatory tenant predicates.
- No dropping fields without migrations.
- No mutable image tags in production where immutable references are required.

Policy-as-code itself needs versions, owners, tests, and an exception process just like other specifications.

## 12. Reviewing Change Semantics

Reviewers should inspect changes that may not stand out in a syntax diff.

### 12.1. Predicates and Logic

- Does changing `AND` to `OR` broaden the result set?
- Does `NOT` interact properly with `NULL`/`UNKNOWN`?
- Did rule priorities change?
- Do closed-world and open-world assumptions differ?
- Did defaults or fallbacks change?

### 12.2. Data Shape and Types

- Are new fields nullable or required?
- Does type widening affect consumers?
- Did timestamp timezones change?
- Is decimal precision/scale sufficient?
- Did an enum gain values old consumers cannot parse?

### 12.3. Ordering and Determinism

- Does a query rely on unguaranteed row order?
- Does parallel execution alter observable ordering?
- Can a solver pick another solution when heuristics change?
- Do replays use identical input snapshots and reference data?

### 12.4. Side Effects and Retries

- Do new functions call networks or persist data?
- Can retries duplicate side effects?
- Are consumers idempotent?
- Does a controller write fields outside its ownership?
- Does the change emit extra notifications or events?

### 12.5. Authorization

- Does the query read additional sensitive tables or columns?
- Are tenant predicates still enforced?
- Do service accounts require new permissions?
- Does a DSL function registry expose new capabilities?
- Do data exports exceed user authorization scopes?

## 13. Schema Evolution and Compatibility

Schema or event contract changes must be reviewed from both producer and consumer perspectives.

### 13.1. Backward Compatibility

Can new consumers read old data? Do new fields have defaults? Do old enums safely handle new values?

### 13.2. Forward Compatibility

Do old consumers ignore new fields or reject events? Are strict parsers pinned to known schemas?

### 13.3. Expand-and-Contract Migration

A standard deployment path:

1. Add new fields or contracts compatibly.
2. Deploy consumers able to read both old and new forms.
3. Deploy producers writing the new fields.
4. Backfill data if necessary.
5. Switch consumers to read the new fields.
6. Confirm zero old readers remain.
7. Remove old fields in a separate change.

Never delete old fields immediately after deploying new producers; older consumers may still be running.

### 13.4. Versioning DSLs and Policies

Policies must track DSL versions, schema versions, and function registry versions. When operator or default semantics change, old policies may require migration or runtime compatibility modes.

Never share a single version number across independent contracts with separate lifecycles.

## 14. Reviewing Queries and Execution Plans

For SQL or query DSL edits, inspect both the query text and the plan.

Check:

- Filter and join predicates.
- Tenant scoping.
- Null semantics.
- Projections and sensitive data.
- Estimated cardinalities.
- Access paths and indexes.
- Join orders/algorithms.
- Sorts, aggregates, and spills.
- Parameter sensitivity.
- Plan variance across representative datasets.

Example edit:

~~~sql
WHERE status = 'PAID'
  AND created_at >= :start_time
~~~

changed to:

~~~sql
WHERE status IN ('PAID', 'REFUNDED')
  AND created_at >= :start_time
~~~

This semantic change can increase row counts, alter index selectivity, and impact reporting. Reviewers must confirm business intent and measure workloads even when SQL parses cleanly and simple unit tests pass.

### 14.1. Plan Diffs Must Capture Context

Record database version, schema/index version, statistics context, representative parameters, and plans. Otherwise, plan diffs may compare non-equivalent environments.

### 14.2. Do Not Force the Optimizer on Intuition

Index hints or plan forcing can help in specific cases, while increasing coupling to engines and data distributions. Apply them only with evidence, an owner, and a review schedule.

## 15. Reviewing Rule Engines, Constraint Models, and DSLs

### 15.1. Rule Engines

Check rule priorities, activations, salience, conflict resolution, recursion, and termination. Adding one rule can cascade into firing many others or creating cycles.

Reviews require tests covering activation order and rule interactions.

### 15.2. Constraint Models

Check domains, invariants, objectives, bounds, and solver termination criteria. A new constraint can make models infeasible or expand search spaces.

Require tests for feasible, infeasible, and boundary cases. Specify whether timeouts indicate no solution found yet or proven unsatisfiability.

### 15.3. DSL Compilers

Review grammars, ASTs, type rules, name resolution, optimizer rewrites, and generated plans. Semantic changes require versioning or migrations for stored sources.

### 15.4. Function Registries and Capabilities

New functions must declare signatures, purity/effects, determinism, costs, timeouts, and usage permissions. Side-effecting functions warrant stricter review than pure functions because retries or reordering alter observable behavior.

## 16. Reviewing Desired-State Changes

For desired-state manifests or configs, verify:

- Resource identity and namespace.
- Field ownership.
- Defaults and admission mutations.
- Selectors/labels affecting resource sets.
- Replicas, storage, networking, and permissions.
- Quotas and capacity.
- Controller behavior and reconciliation.
- Immutable fields.
- Destructive replacements.
- Drift between Git and runtime.

### 16.1. Diffs and Plan Previews

Diff tools highlight which resources will be created, modified, replaced, or deleted. Watch closely for edits causing downtime, volume loss, endpoint changes, or broadened permissions.

### 16.2. Drift Does Not Automatically Justify Overwriting

Runtime state may differ from Git due to emergency fixes, autoscaling, or another managing controller. Before applying, determine who owns the live change and which source is authoritative.

### 16.3. Destructive Changes

Deleting databases, volumes, topics, or secret references requires verifying dependencies and backups/recovery. A manifest diff showing a delete does not reveal whether data can be restored.

## 17. Controlled Rollouts

Even after approval, applying everything at once is rarely ideal.

Strategies include:

- Development/staging before production.
- Canaries by tenant or partition.
- Percentage rollouts.
- Shadow evaluation.
- Dual-read or dual-write during migrations.
- Feature flags.
- Phased schema migrations.
- Batched reconciliation.

### 17.1. Shadow Evaluation

Run the new policy alongside the active policy while logging decision diffs only, without triggering side effects. Compare results on controlled live inputs to detect semantic drift.

Shadow mode must avoid invoking external side effects. Functions in the new policy should be pure or run against snapshots/mocked capabilities.

### 17.2. Canary

Apply changes to a slice of traffic/resources. Monitor latency, error rates, query plans, resource usage, decision distributions, and business metrics.

Canaries require explicit halt criteria. Observing metrics without predefined thresholds leaves rollouts uncontrolled.

### 17.3. Feature Flags

Feature flags toggle behaviors by scope. Flags need owners, defaults, expiration dates, and audits. Uncleaned flags leave branching logic that obscures system state.

### 17.4. Reconciliation Rollouts

For desired-state controllers, applying a manifest can trigger multiple reconcile loops. Monitor convergence, resource replacements, errors, and drift. Never declare rollout complete merely because the API server accepted the manifest.

## 18. Rollback, Forward-Fix, and Migration

Not every change rolls back by reverting a file.

### 18.1. Configuration Rollback

When only versioned policies or configs changed, restoring the previous version may work. Verify the runtime still supports that version's schemas and function registries.

### 18.2. Database Migrations

Schema changes can break data or compatibility with older applications. Forward migrations to repair data may be safer than down scripts.

### 18.3. Emitted Events Cannot Simply Be Recalled

If a new policy emitted events or called external APIs, reverting code does not erase side effects already executed. Compensating actions or reconciliation are required.

### 18.4. Rollback Plans Need Explicit Conditions

Document:

- Signals triggering rollback.
- Who holds authority to decide.
- Which artifact/version to restore.
- Whether any data mutated irreversibly.
- Whether consumers can replay.
- Whether producers or controllers must pause.
- Post-rollback verification steps.

### 18.5. Forward-Fix

Once state advances to a new schema or side effects have fired, forward-fixes can be safer than rollbacks. Data/business owners and operations must jointly agree on the choice.

## 19. Audit Trails and Provenance

Traceable changes record:

- Change/request ID.
- Author.
- Owners and reviewers.
- Approvers.
- Timestamps for proposal, review, approval, and deployment.
- Commit or artifact digest.
- Policy/schema/DSL versions.
- CI outcomes.
- Plan previews or diffs.
- Environment and rollout scope.
- Deployment actor.
- Observed results.
- Related rollbacks/incidents.

### 19.1. Bind Approvals to Artifacts

If artifacts change after approval, require fresh approvals. Digests or immutable versions tie consent to exact reviewed content.

### 19.2. Provenance of Generated Artifacts

Record generator versions, source revisions, and build identities. This verifies generated artifacts match authentic sources and stay reproducible.

### 19.3. Protect Audit Logs

Users authorized to edit policies should not be able to alter or delete audit records for those edits. Enforce retention, access control, integrity protection, and evidence exportability for investigations.

### 19.4. Keep Secrets Out of Change Records

Diffs, plans, and logs can leak literals or sensitive values. Redact secrets, restrict read permissions, and keep only metadata needed for traceability.

## 20. Resolving Ownership and Decision Conflicts

Conflicts arise when two teams edit the same policy, two controllers manage the same field, or one change affects multiple services.

Resolution workflow:

1. Identify the current source of truth and owner.
2. Scope the disputed fields/resources.
3. Review recorded contracts and ownership decisions.
4. Invite owners of affected dependencies.
5. Split changes where possible.
6. Document decisions, rationale, and expiration dates for exceptions.
7. Update the ownership map if responsibilities genuinely shifted.

Never resolve conflicts by letting whichever team writes last win. That creates organizational race conditions.

### 20.1. Decision Records

Key decisions should record:

- Context and problem.
- Alternatives considered.
- Rationale for the chosen option.
- Known impacts and risks.
- Decision owner.
- Review date or sunset conditions.

Decision records help future reviewers understand why current policies exist.

## 21. Transferring Ownership

When a service, schema, or policy moves teams, run a structured handoff.

Handoff checklist:

- New owner and backup confirmed.
- Repository, registry, and runtime permissions updated.
- Runbooks and dependency maps handed over.
- Pending changes and known risks listed.
- Alerts, dashboards, and incident routing updated.
- Secrets/credentials rotated if required.
- Ownership catalog and `CODEOWNERS` updated.
- Former permissions revoked at the right time.
- Explicit acceptance of accountability recorded.

Do not merely change a team name in one file and consider handoff complete while runtime access and incident paging still point to the old team.

## 22. Emergency Changes and Post-Incident Reviews

During live production incidents, rapid edits may be needed to mitigate impact.

Even an emergency change requires at minimum:

- Incident/change ID.
- Requester and executor.
- Emergency justification.
- Scope of change.
- Approver under emergency policy.
- Timestamp and applied artifact.
- Post-change outcome.
- Deadline for retroactive review.

Once stability returns:

1. File a formal change record.
2. Review diffs and emergency decisions.
3. Re-run skipped tests/validations where safe.
4. Verify audit trails and permissions.
5. Record incident follow-up actions.
6. Update runbooks or policies as needed.
7. Revoke temporary bypass privileges.

Emergency paths must never become routine shortcuts around reviews.

## 23. Measuring Change Process Quality

Track:

- Lead time from proposal to deployment.
- Share of changes requiring rework after review.
- Change failure rate.
- Config/policy-related incidents.
- Mean time to detect and recover.
- Share of changes with valid owners and backups.
- Share of artifacts with complete provenance.
- Approval bypass counts.
- Post-deploy reconciliation loops or plan regressions.
- Rollback/forward-fix rates.

Never judge review quality by approval count alone. Multiple approvals do not prove deep review; long review times do not prove strong controls either.

### 23.1. Learning from Failed Changes

After an incident, review:

- Were the right owners assigned?
- Did required reviewers participate?
- Did CI lack a check?
- Did plan previews reflect production accurately?
- Was the rollout small enough?
- Did alerts fire promptly?
- Was rollback viable?
- Did appropriate decision records or runbooks exist?

The aim is improving processes and systems, not blaming individuals.

## 24. End-to-End Example: Changing an Eligibility Policy

Suppose the Order team wants to update a policy so reconciliation reports include both paid and refunded orders.

### 24.1. Proposal

The author specifies:

- Policy owner: Order domain.
- Schema owner: Data platform.
- Consumer: Reconciliation service.
- Status predicate change.
- Expected impact on cardinality and reports.
- Potential need for historical backfill.

### 24.2. Review

The domain reviewer confirms `REFUNDED` semantics. The data reviewer checks enum/status compatibility. The runtime reviewer inspects query plans and data growth. The security reviewer joins if query scope or sensitive data exposure changes.

### 24.3. CI

Pipeline runs:

- YAML/DSL schema validation.
- Type checking.
- Unit tests for `PAID`, `REFUNDED`, and other statuses.
- Integration tests against the database.
- Query plan previews.
- Benchmarks on representative data.
- Per-tenant authorization tests.

### 24.4. Approval

Approvers confirm required reviewers signed off, the diff matches the reviewed version, and the rollout plan defines stop criteria. Approvals bind to the commit/artifact digest.

### 24.5. Rollout

The new policy runs in shadow mode comparing decision distributions. After confirming expected diffs, it enables for a small tenant cohort and ramps up gradually.

### 24.6. Monitoring and Closure

Monitor query latency, rows scanned, reconciled record counts, error rates, and consumer lag. If thresholds breach, halt rollout and revert to the previous policy version or forward-fix per the migration plan.

The change record archives owners, approvals, CI runs, artifact versions, and observed results.

## 25. Ownership and Change Management Checklist

- [ ] Every policy, schema, DSL, and resource has an explicit owner.
- [ ] Backup owners and escalation paths exist.
- [ ] Ownership maps and `CODEOWNERS` are up to date.
- [ ] Branch protection enforces required reviews where needed.
- [ ] Sources of truth are clearly designated.
- [ ] Field ownership across users, controllers, and platform is clear.
- [ ] Change proposals document before/after behavior and blast radius.
- [ ] Risks are classified by impact and recoverability.
- [ ] Domain, data, runtime, security, and operations reviews cover relevant scopes.
- [ ] CI verifies syntax, schemas, semantics, security, and compatibility.
- [ ] Plans/diffs are generated and reviewed where engines support them.
- [ ] Approvals bind to exact artifact versions/digests.
- [ ] Authors and approvers are separated when required by policy.
- [ ] Rollouts specify scope, metrics, and stop criteria.
- [ ] Rollback or forward-fix defines triggers and owners.
- [ ] Audit trails include provenance and are tamper-protected.
- [ ] Emergency changes receive retroactive review.
- [ ] Ownership transfers hand over permissions and runbooks cleanly.
- [ ] Production outcomes feed back into process improvements.

## 26. Core Principles to Remember

Change management in declarative systems starts by identifying who owns affected specifications, data, engines, and resources. Every change needs a goal, scope, semantics, impact assessment, and test evidence. Reviews require the right expertise; approvals must be enforced by permissions and policies; rollouts require observability and recovery plans.

`CODEOWNERS` routes accountability, yet requires branch protection to act as a gate. CI automates verifiable checks without replacing domain review. Plan previews show what the engine intends to execute without replacing runtime monitoring. Reverting source files does not undo already-emitted events, migrations, or external side effects.

**Changes are well-governed only when accountability, decisions, artifacts, and deployment outcomes are all traceable.** Tie ownership to clear boundaries, scale approvals with risk, preserve audit trails, and verify live behavior once the engine applies the specification.
