# Deprecation Plan

In the lifecycle governance of a Domain-Specific Language (DSL), a **deprecation plan** is a controlled plan for retiring a syntax construct, API, schema, plugin, provider, or capability from supported status. The plan details why retirement is necessary, which users and systems are impacted, the replacement options, the transition window, migration steps, readiness criteria for removal, and risk mitigation procedures.

Marking a feature as deprecated is merely an announcement. To actually remove it, the development team must know where it is used, which consumers still depend on it, whether the replacement is mature enough, whether migration preserves semantics, and whether deletion will break active pipelines or projects. A sound plan turns a technical decision into an actionable sequence with owners, milestones, and completion evidence.

For example, suppose a DSL previously supported a `legacyHealthCheck` directive and now offers a clearer `healthProbe` construct. A deprecation plan must specify the version where warnings begin, which compilers still accept the old directive, which projects use it, whether quick fixes convert it safely, when strict mode activates, and which version removes it entirely. If the legacy directive appears in hundreds of repositories or templates, simply emitting a warning and deleting it in the very next release would cause widespread disruption.

~~~mermaid
flowchart TD
    A[Identify candidate] --> B[Assess impact and alternatives]
    B --> C[Approve deprecation plan]
    C --> D[Announce and mark deprecated]
    D --> E[Support migration]
    E --> F[Measure adoption and readiness]
    F --> G{Removal criteria met?}
    G -->|No| E
    G -->|Yes| H[Remove in planned release]
    H --> I[Verify and close lifecycle]
~~~

## 1. What is a deprecation plan?

A deprecation plan is the governance document and workflow managing the retirement of an unsupported or soon-to-be-retired component. It bridges design decisions with the practical migration work faced by consumers.

### 1.1. Goals

The goal is retiring legacy components predictably, minimizing breaking-change risks, providing clear upgrade paths, and avoiding maintaining compatibility code indefinitely.

### 1.2. Scope

Plans can apply to a keyword, field, type, function, plugin API, generated class, CLI option, event contract, endpoint, or entire integration provider.

### 1.3. Governance artifact

A plan typically contains rationale, scope, owner, consumer inventory, replacement, compatibility behavior, timeline, migration steps, communication plan, readiness criteria, rollback/mitigation, and a removal checklist.

### 1.4. Plan vs. marker

A marker is metadata attached to an element and surfaced by the compiler or IDE. A plan governs all activities required to move an element through deprecated, sunset, and removed states.

### 1.5. Plan vs. release notes

Release notes announce a change within a single release. A deprecation plan spans multiple releases and consumer groups across the entire transition period.

## 2. When is a deprecation plan needed?

Not every minor tweak warrants a heavyweight process. Formal plans are essential when a component has active consumers, persisted state, or operational impact.

### 2.1. Unsuitable syntax or APIs

Legacy syntax may be confusing, redundant, or block language evolution. A plan transitions consumers smoothly to the new model.

### 2.2. Architectural shifts

An older provider, plugin interface, or transport may be replaced by a new architecture. Configuration sources, runtime, and deployments all need coordination.

### 2.3. Security issues

An option or API may permit unsafe behavior. The plan might require a shorter transition window, immediate mitigations, and accelerated removal.

### 2.4. Upstream dependencies reaching EOL

External libraries, protocols, or services may lose vendor support. The DSL needs a plan to replace dependencies and verify compatibility.

### 2.5. Evolving schemas or contracts

Fields, event types, or endpoints may transition to newer contracts. Because consumers upgrade independently, inventories and migration coordination are vital.

### 2.6. Excessive maintenance overhead

A rarely used legacy path that inflates code complexity, test matrices, and support burden can be scheduled for removal.

### 2.7. Product or policy shifts

A capability may no longer align with product strategy or organizational policies. The plan must clarify impacts on current users.

## 3. Planning principles

An effective plan balances transparency, safety, migratability, and maintenance cost.

### 3.1. Consumer-first

Start from affected systems and users. Never schedule removal solely because internal code has already been replaced.

### 3.2. Replacement before removal

Whenever possible, make the replacement available and battle-tested before starting the deprecation countdown.

### 3.3. Explicit milestones

Specify the deprecated version, migration checkpoints, target removal version or date, and support windows. If dates remain undetermined, state the exact criteria that will set them.

### 3.4. Published compatibility guarantees

State precisely which compiler/runtime versions still parse or execute legacy configurations and when behavior shifts.

### 3.5. Verifiable migration

Do not merely tell users to "switch to the new API." Provide migration guides, tools, tests, and criteria demonstrating behavioral equivalence.

### 3.6. Ownership and decisions

Every action needs an owner. Every exception needs an approver. Never leave a plan drifting with no one updating it.

### 3.7. Err on the side of safety under uncertainty

If consumers or impacts remain unknown, broaden the assessment and maintain compatibility within supported windows. Never equate missing telemetry with zero risk.

### 3.8. Time-bounded compatibility

Compatibility layers need deadlines or exit criteria. Extensions require documented rationale, owners, and formal decisions.

## 4. Identifying deprecation targets and scope

First pinpoint the exact elements being retired and their associated behaviors.

### 4.1. Element identity

Use stable IDs, namespaces, element kinds, and version ranges. Avoid relying solely on display names when collisions are possible.

### 4.2. Public vs. internal surface

Distinguish public APIs, internal APIs, experimental features, and extension points. Public surfaces carry broader support commitments.

### 4.3. Source-level scope

List every affected keyword, directive, field, type, function, annotation, and syntactic form.

### 4.4. Runtime scope

Determine which runtime behaviors, generated code, service adapters, plugins, providers, and external dependencies are impacted.

### 4.5. Tooling scope

Inspect the parser, formatter, IDE completion, CLI, migration tools, schema registry, doc generators, and CI rules.

### 4.6. Version scope

Record which DSL, compiler, runtime, and plugin versions recognize the element. The same element may sit at different lifecycle stages across versions.

### 4.7. Explicit exclusions

Note cases excluded from the plan, such as LTS branches, private internal APIs, or integrations supported under separate contracts.

## 5. Rationale and change objectives

Users need to understand why the change is happening in order to prioritize and assess migration risks.

### 5.1. Problem statement

Detail concrete flaws of the legacy element: ambiguous semantics, poor extensibility, security gaps, unsupported underlying tech, or frequent user errors.

### 5.2. Desired outcome

State the post-removal target state: a unified API, stronger type safety, fewer dependencies, or safer defaults.

### 5.3. Alternatives considered

Document alternatives weighed—such as keeping as-is, tweaking semantics, aliasing, or full replacement—along with key trade-offs.

### 5.4. User impact

Explain how the change affects source code, builds, runtimes, deployments, data migrations, and operations.

### 5.5. Success measures

Track migrated project counts, remaining legacy consumers, build warning rates, exception counts, or drops in support volume.

### 5.6. Non-goals

Explicitly exclude unrelated issues so the deprecation plan does not suffer scope creep.

## 6. Consumer inventory and dependency discovery

This is often the single most critical step. Realistic timelines are impossible without knowing who uses the element.

### 6.1. Repository search

Scan managed repositories for identifiers, syntax patterns, package coordinates, CLI flags, or schema fields.

### 6.2. Static analysis

Use parsers or semantic indexes to locate true usage accurately, avoiding false positives in comments, string literals, and similar names.

### 6.3. Build telemetry

The compiler can aggregate deprecation diagnostics by project or CI job. Collection must comply with privacy and internal policies.

### 6.4. Runtime telemetry

For APIs or providers, telemetry reveals active runtime callers. Define data scope and retention rules.

### 6.5. Consumer registries

Event/API catalogs or plugin registries can list registered consumers. Keep registries maintained and audit completeness.

### 6.6. Generated and vendored usage

Usage may hide inside generated code, repository mirrors, templates, samples, or vendored packages. Identify owners and update paths.

### 6.7. External consumers

Public DSLs or integrations may have external users outside organizational visibility. Never rely solely on internal repository scans to assume zero usage.

### 6.8. Confidence levels

Document inventory completeness, data sources, and blind spots. "None found" does not guarantee zero consumers.

## 7. Impact analysis

Impact analysis maps how removal ripples across components, teams, and processes.

### 7.1. Source compatibility

Determine whether legacy source parses/compiles on newer versions, where warnings surface, and whether replacements convert automatically.

### 7.2. Binary compatibility

If generated code or runtime APIs compile into artifacts, removal may break linkage for pre-compiled consumers. Evaluate ABI and runtime linkage.

### 7.3. Configuration compatibility

Can older config files still be parsed? If so, are they normalized to the new model while preserving behavior?

### 7.4. Data compatibility

Schema or database migrations may require converting persisted data. Assess legacy fields, defaults, nullability, backfills, and rollbacks.

### 7.5. Runtime behavior

Replacements may alter timeouts, ordering, retries, error handling, or defaults. Compare actual behavior, not just source syntax.

### 7.6. Operational impact

Evaluate downtime, rollout ordering, credentials, monitoring, alerts, runbooks, and rollback capability.

### 7.7. Ecosystem impact

Plugin authors, IDE extensions, generators, tutorials, templates, and partners may require updates. List these stakeholders explicitly in the plan.

### 7.8. Risk classification

Classify risk as low, medium, high, or critical based on consumer count, blast radius, rollback feasibility, and consequences of flawed migration.

## 8. Evaluating the replacement

Do not start the removal countdown before the replacement meets required use cases.

### 8.1. Feature parity

Compare old and new API capabilities. Highlight exact equivalents, intentional shifts, and remaining gaps.

### 8.2. Semantic differences

Identify divergences in defaults, error handling, ordering, type conversions, security, and performance.

### 8.3. Performance

Benchmark the replacement on representative workloads. A cleaner API might run slower or consume extra resources.

### 8.4. Compatibility range

Identify which compiler/runtime versions the replacement needs and whether LTS branches support it.

### 8.5. Documentation and examples

The replacement needs API references, tutorials, samples, and migration guides before asking consumers to switch.

### 8.6. Operational readiness

For services/providers, verify capacity, monitoring, incident response, and support ownership.

### 8.7. Adoption blockers

Record unsupported cases. Resolve critical blockers upfront or grant formal exceptions.

## 9. Timeline and milestones

Timelines convert plans into trackable checkpoints.

| Milestone | Scope | Completion Evidence |
|---|---|---|
| Proposal | Deprecation proposal | Rationale and scope reviewed |
| Assessment | Inventory and impact analysis | Consumer list, risk assessment |
| Replacement ready | New API and docs ready | Tests, docs, support sign-off |
| Deprecation release | Markers and warnings active | Release notes, compiler diagnostics |
| Migration window | Consumers transition | Progress reports and migration evidence |
| Removal candidate | Readiness check | Removal criteria satisfied |
| Removal release | Legacy element deleted | Release and compatibility tests |
| Closure | Adapters cleaned, docs updated | Owner sign-off, catalog updated |

### 9.1. Deprecation release

The version introducing warnings and announcing the replacement. Must align across release notes and metadata.

### 9.2. Migration window

The duration consumers have to update. Length depends on release cadence, consumer count, LTS policies, and automation tooling.

### 9.3. Feature freeze

Halt new feature work on the legacy API immediately upon deprecation, allowing only bug fixes or security patches.

### 9.4. Removal candidate

A release candidate or preview can enforce removal in test environments so consumers detect lingering usage early.

### 9.5. Removal release

The official release that stops accepting the legacy element. Release notes must highlight diagnostics and replacements.

### 9.6. Post-removal monitoring

Monitor upgrade failures, support tickets, build breaks, and unmigrated consumers after removal.

### 9.7. Conditional schedules

When milestones depend on readiness, state advancement criteria explicitly rather than relying solely on fixed calendar dates.

## 10. Versioning and compatibility policy

Plans must conform to the DSL's published versioning rules.

### 10.1. Language version

Source files can declare their DSL version. The compiler uses this to judge whether elements are stable, deprecated, or removed.

### 10.2. Compiler version

Newer compilers may read multiple language versions. Distinguish compiler releases from language semantics.

### 10.3. Semantic versioning

Under SemVer, deprecations typically arrive in minor releases while removals—as breaking changes—land in major releases. Publish the exact policy.

### 10.4. LTS branches

LTS branches may retain legacy compatibility longer. Clarify whether removal hits LTS or only the current mainline.

### 10.5. Compatibility modes

Compatibility flags may allow legacy source to run across a version range. Every mode requires an explicit expiration date or version.

### 10.6. Minimum supported toolchain

Consumers may need to upgrade the compiler or runtime before adopting the replacement. Document minimum versions to prevent migration failures.

### 10.7. Version matrix

Publish supported combinations of source, compiler, runtime, and plugin versions. Test all committed combinations.

## 11. Migration strategies

Migration strategies define how consumers move from old to new.

### 11.1. Big-bang migration

All consumers transition at once. Simple end state, yet risky across numerous repositories or live systems.

### 11.2. Phased migration

Migrate by cohort, domain, environment, or consumer tier. Allows learning from early waves and refining guides.

### 11.3. Strangler approach

Maintain compatibility adapters while new consumers adopt the new API. Gradually shift traffic until the legacy path receives zero calls.

### 11.4. Dual-read

Read both old and new formats during transition. Define explicit precedence if both exist simultaneously.

### 11.5. Dual-write

Writing both old and new representations supports legacy consumers at the cost of divergence risk. Establish a source of truth and reconciliation strategy.

### 11.6. Adapter migration

Adapters translate legacy inputs into the new contract. Instrument adapters with metrics to spot lingering callers.

### 11.7. Consumer-by-consumer

Migrating individual consumers caps blast radius. Track status and owners for every consumer.

### 11.8. Data migration

Storage schema updates require backfills, validation, cutovers, and rollback plans distinct from source migrations.

## 12. Migration tooling and automation

Tooling reduces manual effort and enforces consistent transformations.

### 12.1. Usage scanners

Scanners locate deprecated elements across source, configs, scripts, and generated files. Prefer exact semantic matches over naive text searches.

### 12.2. Codemods

Codemods rewrite legacy AST patterns into modern forms. Rules require version bounds, preconditions, and reporting.

### 12.3. IDE quick fixes

Quick fixes work well for localized edits with clear 1-to-1 mappings. Avoid applying complex multi-file rewrites without showing a diff first.

### 12.4. Bulk migration

Tools running across multiple repositories need dry-runs, scope limits, retries, auditing, and partial-success reporting.

### 12.5. Compatibility analyzers

Analyzers check whether updated source still touches legacy APIs or compatibility adapters.

### 12.6. Migration validation

Post-rewrite, parse, type-check, test, and build. For deployments, generate preview plans and detect drift prior to applying.

### 12.7. Machine-readable reports

Export results in JSON or SARIF containing element ID, file, location, owner, migration status, and diagnostic code.

### 12.8. Tool versioning

Migration tools must be versioned and recorded. Running the same rule on the same source revision should yield deterministic output.

## 13. Governance, ownership, and approvals

Deprecation modifies contracts and therefore requires clear decision workflows and accountability.

### 13.1. Proposal owner

The proposer is responsible for articulating rationale, scope, replacements, and projected impact.

### 13.2. API owner

The DSL/API owner validates semantics, compatibility policies, and removal timing.

### 13.3. Consumer owner

Consuming teams own assessing their migrations and updating their systems.

### 13.4. Security review

For security-driven changes, security teams evaluate mitigations, deadlines, and the risk of prolonged legacy support.

### 13.5. Release manager

The release owner verifies timelines, release notes, support windows, and version matrices.

### 13.6. Approval gates

Removals may require sign-off from owners, consumer representatives, and operations when impact is broad or rollback is hard.

### 13.7. Exception authority

Clarify who can grant exceptions and under what criteria. Never allow teams to bypass policies silently without a record.

### 13.8. Decision records

Preserve decisions, alternatives, rationale, approvers, and review dates so future maintainers understand the history.

## 14. Communication plan

Notices must reach the right audiences at the right times through channels they actively monitor.

### 14.1. Audience segmentation

Segment DSL users, plugin authors, API consumers, platform operators, and partners. Tailor guidance per audience.

### 14.2. Early notice

For major changes, announce in roadmaps or preview releases ahead of the formal deprecation window.

### 14.3. Release notes

Record element, deprecated version, rationale, replacement, and target removal.

### 14.4. Migration guides

Supply before/after examples, behavioral differences, manual steps, and verification instructions.

### 14.5. Direct notification

For known consumers, notify directly through agreed governance channels rather than relying solely on general release notes.

### 14.6. IDE and CLI notices

In-editor and CLI warnings alert developers right as they touch source files. Include links to guides or replacements.

### 14.7. Reminder cadence

Send reminders ahead of removal milestones on a sensible schedule. Avoid alert fatigue from overly frequent notices.

### 14.8. Feedback channels

Provide channels to report blockers, request exceptions, and give feedback on migration tools, backed by clear owners and response SLAs.

## 15. Risk assessment and blast radius

Risk assessment guides caution levels and rollout sequencing.

### 15.1. Consumer count

More repositories, services, tenants, and external consumers mean a wider blast radius.

### 15.2. Criticality

A config used in production authentication or payments carries far higher risk than a local dev option.

### 15.3. Migration complexity

Renaming an identifier is simple; changing workflow semantics or database schemas demands multi-step care.

### 15.4. Reversibility

Fast rollbacks via config or compatibility adapters carry lower risk than destructive data changes or irreversible protocol shifts.

### 15.5. Failure probability

Gauge probability from test coverage, migration tooling quality, input variations, and pilot lessons.

### 15.6. Impact severity

Assess potential downtime, data loss, security exposure, failed deployments, and support load.

### 15.7. Risk matrix

| Probability / Impact | Low impact | Medium impact | High impact |
|---|---|---|---|
| Low probability | Low | Low–Medium | Medium |
| Medium probability | Low–Medium | Medium | High |
| High probability | Medium | High | Critical |

This table is a classification aid; concrete criteria must reflect organizational and domain context.

### 15.8. Mitigation

Mitigations include phased rollouts, compatibility adapters, canaries, backups, feature flags, heightened monitoring, and extended support windows.

## 16. Readiness criteria before removal

Do not remove an element simply because the target calendar date arrived. Verify measurable readiness gates.

### 16.1. Replacement stable

The replacement is released, fully documented, and supported across necessary tooling.

### 16.2. Internal usage cleared

Critical internal repositories and services have migrated or hold approved exceptions.

### 16.3. External consumer assessment

Registered consumers have been notified and tracked. Public contracts respect committed notice periods.

### 16.4. Migration tools validated

Codemods or migration guides have been verified against representative fixtures and projects.

### 16.5. Compatibility tests pass

All committed version combinations have been verified.

### 16.6. Operational readiness

Monitoring, runbooks, rollback/mitigation steps, and support staffing are prepared.

### 16.7. No unresolved critical blockers

Zero unresolved critical or high blockers remain without approved mitigations.

### 16.8. Approval recorded

Owners and release authorities sign off that criteria are met, with decisions recorded.

## 17. Rollout and staged removal

Removal can proceed through progressive stages to limit risk.

### 17.1. Warning-only phase

The compiler emits warnings while still accepting legacy source. This drives inventory and migration.

### 17.2. Strict CI phase

Repositories can enable warnings-as-errors to block new legacy usage while the compatibility runtime remains active.

### 17.3. Opt-in removal phase

Allow projects to opt into future-mode flags to surface post-removal errors early.

### 17.4. Preview releases

Release candidates or preview compilers can reject legacy elements so consumers test ahead of GA.

### 17.5. Canary rollout

For runtime services or providers, shift a subset of consumers to the replacement first and watch metrics.

### 17.6. General removal

Once criteria pass, remove the element in the announced release. Never silently remove early in a patch release unless policy permits.

### 17.7. Post-release monitoring

Watch build failures, support tickets, runtime errors, and usage telemetry. Keep rapid mitigation plans ready if critical consumers were missed.

## 18. Rollback and contingency plans

Not every migration is reversible, yet fallback plans must minimize incident impact.

### 18.1. Source rollback

Consumers can revert migration commits if changes have not shipped. Preserve diffs and verify whether the replacement altered persisted data.

### 18.2. Compatibility patches

Issue an emergency patch restoring a temporary alias or adapter if removal triggers unexpected breakage, within policy boundaries.

### 18.3. Runtime rollback

If a new service/provider fails, shift traffic back to the prior implementation while it remains operational and data-compatible.

### 18.4. Data rollback

Destructive data migrations cannot be directly rolled back. Rely on backups, forward-fixes, or compensating scripts.

### 18.5. Stop criteria

Predefine thresholds to halt rollout—such as error spikes, latency regressions, or unmigrated critical consumers.

### 18.6. Contingency owner

Designate who holds authority to pause, roll back, or extend compatibility before an incident erupts.

### 18.7. Communication during incidents

Broadcast status, impact, and actions through agreed channels. Update timelines if removal is postponed.

## 19. Managing exceptions and LTS

Some consumers cannot migrate on the general schedule.

### 19.1. Exception requests

Requests must document consumer, rationale, impact, duration, and migration plan.

### 19.2. Exception approvals

Owners evaluate safety and support overhead. Security-critical removals may forbid exceptions altogether.

### 19.3. Time-bound exceptions

Every exception needs an expiration or review date. Renewals require fresh justification.

### 19.4. LTS support

LTS branches may retain legacy features across a published window. Keep support branches and current branches clearly separated.

### 19.5. Backport policy

Bug fixes for compatibility layers can backport to LTS. New replacements do not necessarily require backporting if the branch lacks support.

### 19.6. Exception inventory

Maintain a registry of active exceptions and owners so support knows which legacy elements remain active post-removal.

### 19.7. Exit plans

Exceptions need concrete exit conditions: consumer upgrades, dependency replacement, or system retirement.

## 20. Metrics and progress tracking

Metrics indicate whether the plan is advancing or stalled.

### 20.1. Deprecated usage count

Count usages by element, repository, version, and owner. Separate declarations from references if both are tracked.

### 20.2. Active consumer count

Track consumers actively running or building against the legacy contract—not just source files mentioning an identifier.

### 20.3. Migration completion rate

Ratio of migrated consumers to total known consumers. Document denominators and missing telemetry clearly.

### 20.4. Warning trends

Watch whether warnings drop or rise across releases. Rising warnings indicate replacements are unused or templates still generate legacy syntax.

### 20.5. Exception counts

Track open, expiring, and overdue exceptions.

### 20.6. Migration failure rate

Measure codemod failures, compile errors, or runtime regressions post-migration.

### 20.7. Support load

Monitor deprecation-related tickets and incidents. Spikes suggest gaps in guides or defects in replacements.

### 20.8. Removal readiness dashboards

Summarize readiness criteria, owners, milestones, blockers, and sign-offs. Never rely on an unexplained completion percentage alone.

## 21. Managing dependencies and the ecosystem

Deprecations often ripple through multiple dependency layers.

### 21.1. Direct dependencies

Modules calling legacy APIs directly. Easiest to spot via static analysis.

### 21.2. Transitive dependencies

Plugins or libraries using deprecated APIs internally. Consumers do not declare them directly yet break on dependency upgrades.

### 21.3. Plugin ecosystem

Plugin authors need time to update and publish compatible releases. Parallel compatibility APIs may be required.

### 21.4. Generated artifacts

Generated code may hold legacy references. Upgrade generators and regenerate, respecting policies on committing generated files.

### 21.5. Templates and examples

Stale templates perpetuate deprecated usage in new projects. Updating templates is vital to stop accumulating fresh debt.

### 21.6. Documentation dependencies

Old tutorials or snippets get widely copy-pasted. Audit and update versioned docs and managed external samples.

### 21.7. Ecosystem compatibility windows

Plugin registries or marketplaces may need dedicated minimum host version rules and transition deadlines.

## 22. Deprecation plans for schemas, events, and APIs

Integration contracts require tailored transitions because producers and consumers deploy independently.

### 22.1. API endpoints

Publish old and new versions, sunset dates, replacement endpoints, auth behavior, and error mappings.

### 22.2. Event fields

Track consumers reading legacy fields, emit new fields during transition if semantics allow, and set legacy field retirement dates.

### 22.3. Schema versions

Enforce compatibility checks in registries. Never drop fields merely because producers stopped writing them while consumers still read them.

### 22.4. Consumer-driven contracts

Consumer tests express fields/behaviors relied upon. Producers run those contracts to verify changes do not break registered consumers.

### 22.5. Dual publishing

If emitting both old and new events, prevent consumers from processing both messages as duplicate business events.

### 22.6. Data backfills

If new contracts require fields absent from legacy data, decide whether to derive, backfill, or mark unknown.

### 22.7. Sunset enforcement

API gateways or schema registries can reject legacy calls/publishes post-removal. Gate enforcement behind warning and reporting phases first.

## 23. Documentation and release management

Documentation must stay aligned with actual feature lifecycle states.

### 23.1. Deprecation catalog

Maintain a central catalog listing elements, statuses, `since` versions, removal targets, replacements, owners, and migration guides.

### 23.2. API references

Mark deprecated items prominently in API docs. Primary examples must never recommend legacy usage.

### 23.3. Migration guides

Provide concrete steps, before/after code, behavioral mappings, manual workarounds, and verification instructions.

### 23.4. Release notes

Summarize changes per release: newly deprecated, scheduled for removal, removed, and compatibility shifts.

### 23.5. Versioned documentation

Users must read docs matching their deployed version. Diagnostic links should target versioned guides or pages with version selectors.

### 23.6. Support matrices

Show which compiler, runtime, plugin, and LTS versions still support legacy constructs.

### 23.7. Documentation owners

Every change requires an owner responsible for updating docs, examples, and generated references.

## 24. Removal execution and cleanup

Once criteria pass, execute removal as a controlled engineering change.

### 24.1. Remove parser support

Delete legacy grammar branches or parser aliases. If legacy syntax remains recognizable, emit tailored diagnostics pointing to migration guides.

### 24.2. Remove semantic symbols

Purge old symbols or APIs from registries, type environments, and completion indexes.

### 24.3. Remove compatibility adapters

Delete obsolete forwarding methods, conversion shims, and fallback paths.

### 24.4. Remove configuration defaults

Clean out legacy defaults or aliases. Ensure old config files are no longer accepted outside published scopes.

### 24.5. Remove tests and fixtures carefully

Drop tests targeting solely the removed path while retaining migration fixtures and negative tests confirming legacy syntax fails cleanly.

### 24.6. Update generated outputs

Regenerate code or manifests to strip legacy references. Check ownership and stale files before deletion.

### 24.7. Archive active docs

Move legacy docs to migration/archives if historical reference is needed. Keep active docs focused on current usage.

### 24.8. Dependency cleanup

Drop packages or plugins retained solely for legacy compatibility. Audit lockfiles and transitive dependencies.

### 24.9. Final release audit

Confirm release versions, changelogs, migration notes, diagnostics, and support matrices align.

## 25. Testing the deprecation plan and execution

Verify both the code removal and the entire migration and version policy.

### 25.1. Lifecycle tests

Verify stable, deprecated, removal-planned, and removed behaviors at exact version boundaries.

### 25.2. Compatibility matrix

Test legacy source against supported compilers and new source against minimum supported toolchains.

### 25.3. Migration fixture tests

Run migration tools on sample projects and assert against expected outputs.

### 25.4. Semantic equivalence tests

Run pre- and post-migration behaviors on identical inputs to verify equivalent semantics or expected deltas.

### 25.5. Negative tests after removal

On the removal version, legacy usage must fail with diagnostics offering replacement guidance.

### 25.6. Consumer contract tests

Verify new APIs/events/schemas satisfy consumer contracts with zero lingering legacy dependencies.

### 25.7. Rollback drills

Rehearse contingency plans in staging or test environments to verify halt and recovery procedures.

### 25.8. Documentation tests

Validate links, version tags, and replacement metadata. Broken links from diagnostics break the migration experience.

### 25.9. Telemetry validation

Verify usage metrics count target elements accurately without capturing sensitive data. Bad metrics lead to flawed removal calls.

## 26. Sample structure of a deprecation plan

Plans can live as prose docs or machine-readable records.

~~~yaml
deprecation:
  id: DSL-DEP-042
  element: service.legacyHealthCheck
  kind: configuration-option
  owner: platform-dsl
  status: deprecated

  reason: "Replaced by healthProbe with clearer configuration."
  deprecatedSince: "3.2"
  removalTarget: "5.0"

  replacement:
    element: service.healthProbe
    guide: "migration/health-probe"

  compatibility:
    acceptedThrough: "4.x"
    behavior: "Compiler maps legacyHealthCheck to healthProbe.enabled."

  milestones:
    - name: announce
      release: "3.2"
    - name: strict-ci
      release: "4.0"
    - name: removal
      release: "5.0"

  readiness:
    replacementStable: true
    migrationToolAvailable: true
    consumerInventoryReviewed: false

  risks:
    level: medium
    rollback: "Restore compatibility adapter in a patch release if needed."
~~~

### 26.1. Stable ID

Plan IDs remain constant even when messages or dates update. This links issues, diagnostics, release notes, and dashboards cleanly.

### 26.2. Status

Statuses may include `proposed`, `approved`, `deprecated`, `migration`, `removal-ready`, `removed`, or `cancelled`. Enforce clear state transitions.

### 26.3. Milestones

Each milestone specifies an owner, due date, dependencies, and completion evidence—never dates without exit criteria.

### 26.4. Readiness

Readiness criteria should be automatically verifiable checks or explicit human sign-offs.

### 26.5. Risk and rollback

Record risk level, mitigations, stop criteria, and rollback decision authority.

## 27. Example: deprecation plan for a legacy CLI flag

Suppose the CLI has `--legacy-output`, replaced by `--output-format`.

### 27.1. Scope

Identify every command, script, documentation page, and CI template parsing or passing the legacy flag.

### 27.2. Replacement

Map old values to new values. If the new mode introduces extra options, document exact equivalents.

### 27.3. Timeline

For example, warn in 2.8, enable optional CI warnings-as-errors in 3.0, and remove in 4.0. Concrete milestones follow the project's actual release policy.

### 27.4. Inventory

Scan script repositories, CI templates, and permitted CLI telemetry. Record consumer owners and migration status.

### 27.5. Migration tools

Provide codemods for structured YAML pipelines or scripts. For arbitrary shell scripts, manual guides may be safer.

### 27.6. Rollout

Update official templates first, migrate internal CI, then notify public consumers. Monitor unknown-option errors in preview releases.

### 27.7. Removal

Once key consumers migrate and the support window closes, remove the legacy flag and emit a diagnostic suggesting the new flag.

## 28. Common pitfalls

### 28.1. Skipping the inventory

Not knowing who uses an element turns removal into a surprise breaking change. Combine static scans, telemetry, and consumer registries.

### 28.2. Unready replacements

Users receive warnings with nowhere viable to move. Ship stable replacements and migration guides before opening the countdown if possible.

### 28.3. Unrealistic timelines

Short release cycles may be inadequate for large consumer bases or LTS policies. Ground timelines in realistic cadence and complexity.

### 28.4. Missing owners

Plans stall when proposers switch teams. Assign owners per action and one accountable owner for the entire plan.

### 28.5. Relying solely on telemetry

External or offline consumers will not appear in internal metrics. Document inventory confidence and sources.

### 28.6. Syntax-only migrations

Source compiles cleanly yet runtime behavior shifts. Verify semantics, defaults, ordering, security, and operations.

### 28.7. No rollback plan

An irreversible removal can trigger an outage. Define stop criteria and contingencies upfront.

### 28.8. Indefinite exceptions

Unbounded exceptions lock in compatibility debt forever. Require owners, review dates, and exit criteria.

### 28.9. Forgetting to update templates

New projects keep spawning with deprecated APIs even after existing ones migrate. Update templates, samples, and generators.

### 28.10. Removing too much at once

Bundling unrelated removals in one release widens blast radius and obscures root causes. Batch changes by dependencies and rollback safety.

### 28.11. No post-removal monitoring

Breakage may surface in uninventoried consumers. Monitor support signals and keep hotfix paths ready.

### 28.12. Conflating removal with LTS branches

Users may expect LTS branches to keep legacy support. Clearly publish branch and version support matrices.

## 29. Principles for designing deprecation plans

A sound deprecation plan makes retirement trackable, verifiable, and adjustable.

### 29.1. Define precise scope

Record element IDs, version ranges, source/runtime/tooling surfaces, and exclusions.

### 29.2. State rationale and replacement

Explain the problem, target outcome, and replacement. Verify the replacement serves critical use cases.

### 29.3. Inventory before setting timelines

Discover consumers and dependencies prior to locking removal dates. Document data confidence.

### 29.4. Assess impact and risk

Evaluate source, binary, config, data, runtime, operations, and ecosystem impacts with matching mitigations.

### 29.5. Assign milestone owners

Every phase has an accountable person, due date, dependencies, and completion evidence.

### 29.6. Provide migration tooling

Supply codemods, scanners, quick fixes, adapters, or manual guides tailored per consumer type.

### 29.7. Enforce measurable readiness

Never remove solely because a date arrived. Verify consumer progress, replacement stability, migration tests, operational readiness, and sign-offs.

### 29.8. Time-bound compatibility

Every alias and adapter needs a removal target or exit criteria. Track LTS and exceptions separately.

### 29.9. Communicate across channels

Align diagnostics, IDEs, CLIs, release notes, migration guides, catalogs, and direct notices.

### 29.10. Prepare rollbacks

Establish stop criteria, contingency owners, and recovery plans prior to rollout.

### 29.11. Test lifecycle end-to-end

Verify version bounds, migrations, semantic equivalence, removal diagnostics, contracts, and rollbacks.

### 29.12. Close plans with evidence

Post-removal, update catalogs, docs, dependencies, adapters, and metrics; log sign-offs and remaining exceptions.

## 30. Key terminology

| Term | Meaning |
|---|---|
| Deprecation Plan | Governance plan for retiring a component |
| Deprecation Lifecycle | Progression from stable to deprecated and removed |
| Consumer Inventory | List of projects, services, or systems using the element |
| Impact Analysis | Evaluation of scope and consequences of removal |
| Replacement | Substitute API, syntax, or capability |
| Migration Window | Period allocated for consumers to transition |
| Removal Target | Planned version or date for deletion |
| Readiness Criteria | Gates required before removal proceeds |
| Compatibility Layer | Shim keeping legacy consumers functional |
| Migration Tool | Utility aiding source/configuration updates |
| Codemod | Structural source rewriting tool |
| Consumer-driven Contract | Contract verified against real consumer expectations |
| Sunset Date | End-of-support date for an API or integration |
| LTS | Long-term support branch |
| Exception | Approved extension allowing continued legacy use |
| Blast Radius | Potential impact scope of a change |
| Staged Rollout | Phased deployment across waves |
| Canary | Migrating a small subset first for observation |
| Stop Criteria | Thresholds halting a rollout |
| Rollback Plan | Plan to revert or recover upon incident |
| Dual Read | Reading both old and new representations |
| Dual Write | Writing both old and new representations |
| Removal Readiness | State where removal gates are satisfied |
| Deprecation Catalog | Central registry of deprecated elements and plans |
| Migration Progress | Consumer transition completion level |
| Compatibility Matrix | Table of supported version combinations |
| Post-removal Monitoring | Tracking errors and usage after removal |
| Decision Record | Log capturing rationale, alternatives, and approvers |

A deprecation plan allows a DSL to evolve without turning every improvement into a compatibility crisis. It must pinpoint affected elements and consumers, prove replacements are ready, establish owned timelines, deliver migration tools, and gate removal on verified readiness criteria. Combining inventories, impact/risk analysis, communication, compatibility windows, exception tracking, rollbacks, and lifecycle testing turns legacy retirement into a predictable, governed process rather than an isolated code deletion.
