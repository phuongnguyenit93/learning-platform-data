# Release Schedule

## 1. What is a release schedule in DSL lifecycle governance?

A **release schedule** is a plan that defines the timing, cadence, and milestones at which a product version is prepared, verified, published, deployed, and supported.

For a Domain-Specific Language (DSL) platform, a single release may encompass multiple components:

- Grammar, lexer, and parser.
- Semantic analyzer, type system, and compiler.
- Runtime or workflow engine.
- Host API and plugin SDK.
- CLI, editor extensions, and Language Server.
- Built-in functions, libraries, and templates.
- Documentation, examples, and migration guides.
- Schemas, configurations, and persisted data.

These components may carry different versions and release cadences. A new parser might require a new runtime; a new plugin might require a newer host API level; documentation may need updates at the exact time syntax changes.

A release schedule helps the project team coordinate those changes so users know when new features arrive, when upgrades are required, which versions remain supported, and how to revert to an earlier version when needed.

A good release schedule balances the speed of delivering improvements to users against quality, compatibility, operability, and risk exposure.

## 2. Why does a DSL project need a clear release schedule?

DSLs are often embedded into business workflows or host applications. A small syntax or semantic change can impact numerous existing DSL projects.

A release schedule helps:

1. Predict when features, patches, and compatibility changes will arrive.
2. Coordinate compiler, runtime, plugins, editor, and documentation.
3. Allocate sufficient time for testing and migration.
4. Prevent releasing with known critical defects.
5. Notify users and integrating teams in advance.
6. Maintain support windows and security patches.
7. Prepare rollout, rollback, and post-release support.
8. Track the quality of each release.

Without a clear schedule, teams may update APIs at mismatched times, documentation may describe unreleased syntax, or plugins may be forced into abrupt upgrades.

### 2.1 Release schedules are not rigid promises

Target dates are planning tools. If a severe regression or data risk is discovered, the team can delay the release based on published criteria.

Crucially, any delay decision must have a documented rationale, an owner, and updated communications to stakeholders.

### 2.2 The release schedule is part of the user contract

Publishing a cadence, support window, or end-of-support date establishes operational expectations. Schedule changes must be communicated and managed responsibly.

## 3. Types of release cadences

No single cadence fits every product. The choice depends on maturity, risk profile, and how users deploy the DSL.

| Model | Characteristics | Best Suited When |
|---|---|---|
| Fixed cadence | Releases on a fixed cycle | Predictability is required |
| Release train | Ready changes board the next scheduled train | Multiple teams need coordination |
| Continuous delivery | Releases frequently upon passing gates | Automated pipelines and controlled risk |
| Feature-based | Releases when a group of features completes | Small products or clear feature milestones |
| LTS cadence | Long-term support branch with periodic updates | Customers require long-term stability |
| Patch-on-demand | Emergency patches during incidents | Addressing security issues or critical bugs |

### 3.1 Fixed cadence

For example, releasing minor updates monthly and patches as needed. A fixed cadence helps customers schedule upgrades and helps teams plan capacity.

### 3.2 Release train

A release train has a content cutoff date and a recurring release date. Features that miss readiness criteria wait for the next train instead of delaying the entire schedule.

### 3.3 Continuous delivery

Every change can reach production once pipelines, approvals, and rollout policies pass. This model relies heavily on feature flags, backward compatibility, and strong rollback mechanisms.

### 3.4 LTS and support branches

Long-Term Support (LTS) versions receive patches over an extended window, typically prioritizing security fixes and low-risk bug fixes. New features go into the development branch or main release train.

### 3.5 Patch-on-demand

Emergency patches can ship outside the standard cadence for security vulnerabilities or high-impact defects. This uses a streamlined workflow that still preserves verification, approval, and release communication.

## 4. Distinguishing release, deployment, and rollout

These terms are related, though not synonymous.

| Concept | Meaning | Example |
|---|---|---|
| Release | A packaged and published version | DSL Platform 3.4.0 |
| Deployment | Placing an artifact into an environment | Deploy runtime 3.4.0 to staging |
| Rollout | Gradually exposing a version or feature to users | Enable new compiler for 10% of tenants |
| Promotion | Moving the same artifact to the next environment | Staging to production |
| Rollback | Reverting to a previous version or state | Shift traffic back to runtime 3.3.2 |
| Hotfix | An emergency fix | 3.3.3 to patch a critical bug |

A release may be published without being rolled out to all tenants yet. Conversely, an internal deployment may simply be a pre-release verification step.

For a DSL running across multiple host applications, publishing compiler packages and deploying runtime servers may occur at different times. The schedule must specify which milestones apply to each target.

## 5. Lifecycle of a release

A release typically passes through these stages:

~~~text
Plan
  |
  v
Develop
  |
  v
Integrate
  |
  v
Feature complete
  |
  v
Code freeze
  |
  v
Release candidate
  |
  v
Validation and approval
  |
  v
Publish
  |
  v
Rollout and monitor
  |
  v
Maintain / retire
~~~

### 5.1 Planning

Select goals, scope, dependencies, owners, and target dates.

### 5.2 Development

Teams implement features, bug fixes, documentation, and migrations.

### 5.3 Integration

Integrate changes across the compiler, runtime, plugins, editor, and dependent services.

### 5.4 Feature complete

No additional features are accepted for the release barring an explicit decision. The team focuses on finishing and bug fixing.

### 5.5 Code freeze

Restrict changes to the release branch. Only fixes meeting defined criteria are merged.

### 5.6 Release candidate

Package a candidate version for testing in production-like environments.

### 5.7 Approval

Confirm the release meets quality, security, compatibility, documentation, and operational gates.

### 5.8 Publish and rollout

Publish artifacts, announce release notes, and deploy per the rollout plan.

### 5.9 Maintain and retire

Monitor defects, publish patches, support migrations, and end support when the window closes.

## 6. Release planning

Planning should start from user goals and technical risks.

### 6.1 Define objectives

Examples:

- Support a new syntax construct.
- Improve diagnostics and source mappings.
- Add a host API capability.
- Improve compiler performance.
- Fix runtime bugs.
- Upgrade dependency versions.
- Patch security vulnerabilities.

Each objective must specify its benefit and verification criteria.

### 6.2 Define scope

State planned features, bug fixes, migrations, API changes, documentation, platform support, and items explicitly excluded from the release.

### 6.3 Dependency analysis

For example, a new feature might require:

~~~text
New DSL syntax
      |
      v
Parser and AST
      |
      v
Semantic model
      |
      v
Compiler backend
      |
      v
Runtime capability
      |
      v
Editor support and docs
~~~

Build a dependency graph to determine execution order and which teams must coordinate.

### 6.4 Estimation and buffers

Base estimates on realistic tasks and dependencies. Reserve buffers for integration, bug fixing, migration, and release operations. Never allocate 100% of time solely to feature development.

### 6.5 Owners and decision makers

Every deliverable needs an owner. Clarify who decides scope, who approves the release, and who holds authority to delay.

### 6.6 Risk register

Record risks such as breaking syntax, persisted state migration, plugin compatibility, dependency vulnerabilities, performance regressions, and lack of rollback capability.

## 7. Milestone schedules and release calendars

A release calendar displays key milestones so teams stay aligned.

Example six-week cycle:

| Week | Milestone | Key Activities |
|---|---|---|
| 1 | Planning | Finalize goals, owners, and dependencies |
| 2–3 | Development | Implement features and tests |
| 4 | Feature complete | Complete features, docs, and integration |
| 5 | Stabilization | Code freeze, regression testing, and release candidate |
| 6 | Release | Approval, publish, rollout, and monitoring |

This is an illustrative schedule. Actual cadence should adjust to product size and team capacity.

### 7.1 Milestones with owners

Every milestone needs an owner and completion criteria—not just a date on a calendar.

### 7.2 Dependent milestones

For example, the plugin SDK release date depends on finalizing the API contract. If an upstream dependency slips, consumer schedules must be updated.

### 7.3 Timezone-aware schedules

For distributed teams, specify timezones for code freeze, approvals, and deployments. Avoid ambiguity where one local time is interpreted differently across regions.

### 7.4 Schedule changes

When milestones shift, update the calendar, issue tracker, and notify affected teams. Do not leave stale dates lingering in other documents.

## 8. Versioning of the DSL and product

The release schedule must pair with a versioning policy.

### 8.1 Product version

The product version may represent the compiler, runtime, CLI, or a compatible bundle.

### 8.2 Language version

The DSL language version defines the grammar and semantics source code follows. A newer compiler may support multiple language versions.

Example:

~~~text
compiler version: 4.2.0
language version: 3
runtime API level: 2
plugin API level: 5
~~~

These versions may differ and must be stated explicitly.

### 8.3 Semantic Versioning

SemVer typically uses `MAJOR.MINOR.PATCH`:

- MAJOR: changes incompatible with the public contract.
- MINOR: compatible feature additions.
- PATCH: bug fixes compatible with the existing contract.

SemVer is only meaningful when the project clearly defines its public API and change classification rules.

### 8.4 Pre-release versions

Alpha, beta, preview, or release candidate builds allow early user testing. Clarify stability guarantees, support expectations, and migration policies for pre-releases.

### 8.5 Build metadata

Build numbers or commit identifiers help trace artifacts. Do not use build metadata as a substitute for version contracts.

### 8.6 Version compatibility matrix

Document which compiler/runtime/plugin/host combinations are supported. Example:

| Compiler | Runtime | Plugin API | Status |
|---|---|---|---|
| 4.2 | 4.2 | 5 | Supported |
| 4.2 | 4.1 | 5 | Supported if features do not require new runtime |
| 4.2 | 3.x | 5 | Unsupported |
| 4.1 | 4.2 | 4 | Check compatibility policy |

Actual matrices must be maintained according to the product contract.

## 9. Feature freeze and code freeze

Freezes establish a stabilization window before release.

### 9.1 Feature freeze

After feature freeze, no new features enter the release. The team concentrates on polishing existing features and fixing bugs.

### 9.2 Code freeze

Code freeze restricts all changes. Only approved fixes may merge into the release branch.

### 9.3 Exception process

An exception requires:

- Rationale and urgency.
- Scope of change.
- Regression risk.
- Test plan.
- Approver.
- Rollback plan if needed.

### 9.4 Freezes do not halt work

Teams can continue developing on the main branch or for the next release. Freezes apply strictly to the stabilizing branch or artifact.

### 9.5 When to delay

If critical bugs remain, data migration is unsafe, compatibility is unverified, or release artifacts are non-reproducible, consider delaying rather than bypassing gates.

## 10. Release branches and source control

Branching strategies separate ongoing development from release stabilization.

### 10.1 Mainline development

New features integrate into the main branch via standard review and test workflows.

### 10.2 Release branch

Once scope stabilizes, create a release branch for bug fixes and artifact preparation.

### 10.3 Patch branch

Older still-supported versions may need dedicated branches for security or bug patches.

### 10.4 Cherry-picking

Fixes from `main` can be cherry-picked to a release branch. Check for conflicts and test on the exact target version branch.

### 10.5 Tags

Release tags should point to the approved commit used to build artifacts. Never silently move a published tag to alter release contents.

### 10.6 Reproducible builds

Building the same source, toolchain, and dependencies should yield verifiable artifacts. Record commits, tool versions, dependency locks, and build metadata.

## 11. Release gates: criteria to publish

Release gates are conditions that must pass before publishing or rolling out.

### 11.1 Functional gate

Committed behaviors must meet acceptance criteria. Compiler and runtime must handle primary use cases.

### 11.2 Test gate

Run appropriate suites: unit, parser, semantic, golden, integration, runtime, and regression tests.

### 11.3 Compatibility gate

Verify:

- Does legacy DSL source still run?
- Did API/host/plugin contracts change?
- Is persisted workflow state still readable?
- Are legacy configurations still valid?
- Is the migration guide ready?

### 11.4 Security gate

Review dependencies, secrets, permissions, signing, vulnerabilities, and capability changes.

### 11.5 Performance gate

Evaluate compile time, memory, runtime latency, throughput, and resource usage under representative workloads.

### 11.6 Documentation gate

Tutorials, references, release notes, deprecation notices, and migration guides must match the behavior being released.

### 11.7 Operational gate

Confirm monitoring, alerts, deployment procedures, rollback paths, and on-call support staffing.

### 11.8 Approval

Gates require recorded outcomes and owners. Do not treat a green CI pipeline as a substitute for risk assessment or required human approvals.

## 12. Release candidates and beta programs

A release candidate (RC) is an artifact close to the final release used for final validation.

### 12.1 RC numbering

Example:

~~~text
4.2.0-alpha.1
4.2.0-beta.1
4.2.0-rc.1
4.2.0-rc.2
4.2.0
~~~

If an RC has defects requiring fixes, cut a new RC and preserve metadata from previous RCs.

### 12.2 Beta users

Select users with representative use cases who can provide feedback and tolerate beta stability levels.

### 12.3 Feedback loop

Collect issues, crashes, compatibility reports, and feature adoption metrics. Triage into bugs, usability issues, and feature requests.

### 12.4 RC promotion criteria

Define criteria to promote an RC: zero blocker defects, passing test gates, verified compatibility, and ready documentation.

### 12.5 Do not treat betas as production guarantees

Explicitly state support levels, potential data re-migration needs, and pre-release limitations.

## 13. Coordinated releases across DSL components

A DSL platform has multiple interdependent artifacts.

### 13.1 Compiler and runtime

The compiler may generate IR or bytecode that the runtime must interpret. Releases must verify compatibility between producer and consumer.

### 13.2 Plugin SDK and host

The plugin SDK must publish supported API levels and host versions. Newer hosts may maintain compatibility with older plugins over a support window.

### 13.3 CLI and Language Server

The CLI and Language Server may share a compiler library while following separate cadences. Ensure proper protocol and capability negotiation.

### 13.4 Standard library

Adding or modifying built-in functions can affect name resolution, overloads, and runtime behavior. Maintain release notes and language version policies.

### 13.5 Documentation and examples

Examples must be verified against the released version. New syntax should not appear in official tutorials before a stable compiler supports it, unless marked as preview.

### 13.6 Artifact manifest

A release manifest can record version, checksum, signature, source revision, dependencies, and compatibility ranges.

## 14. Migration and deprecation in the release schedule

Breaking changes need a transition roadmap.

### 14.1 Introduce

Introduce new APIs or syntax in a version where they can run alongside legacy forms.

### 14.2 Deprecate

Mark old constructs as deprecated, emit appropriate diagnostics or warnings, and provide replacement guidance.

### 14.3 Migration window

Give users time to update sources, plugins, and host integrations. Duration depends on impact severity and support policy.

### 14.4 Migration tools

Where feasible, provide codemods or automated commands to transform syntax/configurations. Tools should preview diffs and avoid overwriting data without controls.

### 14.5 Remove

Remove legacy APIs/syntax only in major versions or published milestones. State the final supported version and how older source is handled.

### 14.6 Persisted state

Running workflows or stored ASTs/IRs may span multiple releases. Provide migrations or backward-compatible readers so process state is not lost.

## 15. Release notes and communication

Release notes help users understand what changed and what actions to take.

### 15.1 Structure of release notes

A typical layout includes:

- Highlights.
- New features.
- Improvements.
- Bug fixes.
- Breaking changes.
- Deprecations.
- Security fixes.
- Migration steps.
- Known issues.
- Supported versions/platforms.

### 15.2 Write from user impact

Describe the change and practical consequences. For instance, rather than just writing "Parser refactored," state which grammar constructs are supported, which diagnostics changed, and whether users need to modify source files.

### 15.3 Migration guides

For breaking changes, supply before/after examples, ways to detect legacy source, migration commands, and verification steps.

### 15.4 Advance notice

Announce deprecations and sunsets early enough for users to plan.

### 15.5 Communication channels

Select appropriate channels such as changelogs, release pages, product emails, developer portals, or in-product notices. Ensure consistent ownership and update timing.

## 16. Rollout and progressive delivery

Not every release should be enabled for all users simultaneously.

### 16.1 Internal rollout

Deploy to internal teams to validate artifacts and telemetry.

### 16.2 Canary

Expose to a small cohort of tenants or traffic. Monitor error rates, latency, crashes, and business outcomes.

### 16.3 Percentage rollout

Incrementally raise user traffic percentages if metrics stay within acceptable thresholds.

### 16.4 Ring deployment

Rings can be structured as:

1. Internal.
2. Early adopters.
3. Small production cohort.
4. General availability.

### 16.5 Feature flags

Feature flags decouple code deployment from feature activation. Flags need an owner, default value, scope, and removal review date.

### 16.6 Tenant-specific rollout

For multi-tenant DSL platforms, roll out by tenant or workspace. Ensure flags and configurations cannot leak across tenants.

### 16.7 Promotion criteria

Each rollout step needs clear metrics and observation windows. Do not increase traffic merely because no alert fired within a few minutes if workloads require longer cycles to surface issues.

## 17. Post-release monitoring

A release is not finished when artifacts are published.

### 17.1 Technical metrics

Monitor:

- Compiler success/failure rates.
- Parse and compile latency.
- Runtime error and timeout rates.
- Memory/CPU consumption.
- Queue depth and worker utilization.
- Plugin load failures.
- API latency and error rates.
- Crash or restart counts.

### 17.2 User-impact metrics

Measure workflow completion rates, projects needing migration, frequency of new diagnostics, rollback rates, and related support tickets.

### 17.3 Error budgets

If the organization uses SLOs/error budgets, releases may be throttled when reliability falls below target. Policy must specify who decides and conditions to resume releases.

### 17.4 Alert ownership

Every alert needs an owner and runbook. Unowned alerts simply generate noise.

### 17.5 Feedback windows

Define the observation window required before declaring a rollout stable. For periodic workloads, observe across full business cycles.

## 18. Rollback and forward fix

When a release causes failures, the team must choose a recovery approach.

### 18.1 Rollback

Revert to the previous artifact or version if it remains compatible with current data and state.

### 18.2 Forward fix

Ship a new patch when rollback is unsafe or schemas have already changed.

### 18.3 Databases and persisted state

Rolling back a binary does not automatically undo data migrations. Know whether migrations are reversible or require forward migrations.

### 18.4 DSL source compatibility

If the new compiler accepted new syntax and users saved programs using it, rolling back to the old compiler may fail to parse those files. Check language versions and migrations.

### 18.5 Runtime side effects

Rollback cannot automatically undo sent emails, processed payments, or emitted events. Compensation and reconciliation may be required.

### 18.6 Rollback triggers

Predefine thresholds such as crash rates, data integrity errors, workflow failures, or security indicators. Record rollback decisions.

### 18.7 Rollback drills

Practice rollbacks in staging or test environments to learn realistic timings, dependencies, and limits.

## 19. Hotfixes and security releases

Certain issues cannot wait for the next release train.

### 19.1 When a hotfix is needed

- Actively exploited security vulnerability.
- Data loss or corruption.
- Runtime unable to execute critical workloads.
- Widespread regression.
- Severe compatibility break.

### 19.2 Streamlined workflow

Hotfixes still require:

1. Defining scope and severity.
2. Selecting affected branches/versions.
3. Creating the smallest possible fix.
4. Running targeted tests and related regression checks.
5. Emergency review/approval.
6. Building and signing artifacts.
7. Controlled deployment.
8. Monitoring and notification.

### 19.3 Patching multiple branches

If multiple versions remain supported, determine which branches need patching. Never assume a fix written for a newer version applies safely to older branches.

### 19.4 Security advisories

Notices must specify affected versions, severity, mitigations, fixed versions, and required user actions per disclosure policy.

### 19.5 Post-hotfix review

After handling the emergency, complete full standard reviews, add missing tests, and document why regular processes missed the issue.

## 20. Support windows and end-of-life

Every version requires a clear support lifecycle.

### 20.1 Support statuses

Statuses may include:

- Current: actively maintained current release.
- Maintenance: receives bug/security fixes only.
- LTS: receives long-term support.
- Deprecated: still functional, scheduled for replacement.
- End of Support: no longer receives routine support.
- End of Life: no longer released or maintained.

### 20.2 Support policy

State support durations, patch types delivered, support levels, and how to access support.

### 20.3 EOL notices

Announce deprecated/retired versions, effective dates, replacement versions, and upgrade instructions.

### 20.4 Legacy source

If older language versions are dropped by newer compilers, provide migration paths or a compiler compatibility window.

### 20.5 Extended support

Contractual extended support may exist, though it must be clearly distinguished from default support.

## 21. Risk management in the release schedule

Risks must be evaluated throughout planning and rollout.

### 21.1 Compatibility risk

Changes to syntax, AST, host APIs, plugin contracts, or persisted schemas can break consumers.

### 21.2 Integration risk

Unsynchronized module releases can create unsupported version combinations.

### 21.3 Security risk

Dependencies, plugin signing, permissions, or runtime isolation may shift.

### 21.4 Operational risk

Deployment, migration, monitoring, or rollback mechanisms might not be ready.

### 21.5 Capacity risk

A release might increase CPU/memory usage, queue depth, or API load.

### 21.6 Mitigation

For each risk, record likelihood, impact, owner, mitigation, detection signals, and fallback. Update the risk register as new information surfaces.

## 22. Release responsibilities and coordination

A release involves multiple teams.

| Role | Responsibility |
|---|---|
| Release manager | Coordinates schedule, scope, status, and go/no-go |
| Product owner | Validates user value and priorities |
| Compiler/runtime owner | Owns behavior and technical readiness |
| QA/test owner | Provides verification results |
| Security owner | Assesses risks and security gates |
| DevOps/platform | Build, signing, deployment, and monitoring |
| Documentation owner | Release notes and migration guides |
| Support/customer success | Prepares support and user communications |

### 22.1 Go/no-go meeting

Review scope, gate status, known issues, risks, rollout, and rollback. Record the decision, decision maker, and remaining actions.

### 22.2 Escalation

When gates fail or milestones slip, clarify who decides to delay, cut scope, or accept risk under policy.

### 22.3 Single release record

Maintain a unified release record holding version, commit, artifacts, checksums, test results, approvals, release notes, and rollout status.

## 23. Release metrics and cadence improvement

Tracking metrics evaluates whether the schedule is realistic and the product is stable.

| Metric | Meaning |
|---|---|
| Release frequency | Number of releases within a time period |
| Lead time for changes | Time from commit to release |
| Change failure rate | Percentage of releases causing incidents or rollbacks |
| Time to restore | Recovery duration following a release failure |
| Patch latency | Time from bug confirmation to patch release |
| Adoption rate | Percentage of users upgrading to new versions |
| Deprecation completion | Degree to which consumers have left legacy APIs/versions |

Metrics must be interpreted in context. High release frequency does not automatically prove high quality; slow releases are not automatically safer.

### 23.1 Cadence reviews

Periodically examine:

- Are releases frequently delayed?
- Are code freezes excessively long?
- Are there too many hotfixes?
- Do users have adequate migration windows?
- Which gates commonly cause bottlenecks?
- Do rollouts catch issues early enough?

### 23.2 Changing cadence

If changing cadence, communicate new milestones, support policies, and how already planned releases transition.

## 24. Common pitfalls

### Scheduling by dates alone

Calendars show release dates without owners, dependencies, or exit criteria.

**Remedy:** give every milestone an owner, deliverables, and completion criteria.

### Cramming features at the end of the cycle

Large changes merge right before code freeze with inadequate integration time.

**Remedy:** scope control, feature freezes, and release trains.

### Releasing the compiler while forgetting the runtime

The compiler emits new IR or bytecode that the production runtime does not understand.

**Remedy:** compatibility matrices and coordinated releases.

### Confusing release with deployment

Artifacts are published, yet users do not know which versions are active or supported.

**Remedy:** separate release, deployment, rollout, and promotion in the calendar.

### Missing migration windows

Breaking changes ship without giving consumers enough time to upgrade.

**Remedy:** deprecation notices, migration guides, and support windows.

### Unprepared rollbacks

Rolling back binaries leaves data or DSL source incompatible.

**Remedy:** validate rollback alongside schemas, persisted state, and external side effects.

### Updating release notes too late

Users do not know syntax, APIs, or behaviors changed.

**Remedy:** maintain changelogs continuously during development and review before publishing.

### Undertested hotfixes

Emergency fixes introduce regressions on older branches or skip signing.

**Remedy:** an emergency release process with streamlined yet recorded gates.

### No post-release monitoring

Defects surface only on real workloads without metrics or owners.

**Remedy:** phased rollouts, alerts, and feedback windows.

## 25. Process for building a release schedule

When scheduling a DSL version, follow these steps:

1. **Define objectives:** what value does the version deliver?
2. **Lock scope:** features, fixes, migrations, and exclusions.
3. **Analyze dependencies:** compiler, runtime, plugins, editor, host, and docs.
4. **Select cadence:** fixed, release train, continuous, or LTS.
5. **Set milestones:** planning, feature complete, freeze, RC, approval, publish, and rollout.
6. **Assign owners:** every deliverable and gate has an accountable owner.
7. **Assess compatibility:** language, API, plugin, schema, and persisted state.
8. **Build test plan:** functional, regression, security, performance, and integration.
9. **Prepare migration:** deprecations, tools, and support windows.
10. **Prepare release artifacts:** versions, tags, checksums, signatures, and manifests.
11. **Prepare communications:** release notes, known issues, and migration guides.
12. **Define rollout:** canary, rings, feature flags, and promotion criteria.
13. **Define rollback:** triggers, owners, artifacts, and affected data.
14. **Monitor:** metrics, alerts, support feedback, and incidents.
15. **Review cadence:** capture lessons to improve the next cycle.

## 26. Comprehensive example: DSL Platform 4.2 release schedule

Suppose the platform prepares version 4.2 introducing new rule syntax, improved diagnostics, and additional host APIs.

### 26.1 Scope

- Add pattern matching syntax.
- Improve source ranges for diagnostics.
- Add read-only host functions.
- Update CLI and Language Server.
- Add migration guide for the new language version.

### 26.2 Dependencies

~~~text
Grammar update
     |
     v
Parser / AST
     |
     v
Semantic analysis
     |
     +------> Diagnostics
     |
     v
Compiler backend
     |
     +------> Runtime compatibility
     |
     +------> CLI / Language Server
     |
     v
Documentation and examples
~~~

### 26.3 Calendar

| Milestone | Illustrative Timing | Exit Criteria |
|---|---|---|
| Planning | Week 1 | Scope and owners confirmed |
| Feature complete | Week 4 | Core features integrated |
| Code freeze | Week 5 | Only approved fixes accepted |
| RC1 | Week 5 | Artifacts built and signed |
| RC validation | Week 6 | Test, compatibility, and security gates pass |
| GA | End of Week 6 | Go/no-go approved |
| Canary | Post-GA | Metrics within thresholds |
| General rollout | Post-canary | Zero new blockers |

### 26.4 Compatibility

Compiler 4.2 supports both old and new language versions. Runtime API levels are published. Plugin API preserves compatibility with supported versions; new host functions appear only when capabilities are granted.

### 26.5 Release gates

Run parser, semantic, golden, runtime integration, plugin compatibility, and security checks. Generated artifacts are verified against corresponding runtimes.

### 26.6 Rollout

Deploy internally, then to beta tenants, followed by production canary. Track compile error rates, runtime failures, latency, and host API permission denials.

### 26.7 Rollback

If the new compiler produces incompatible IR, halt rollout and shift traffic back to the prior compiler/runtime pair. Inspect sources already using new syntax and persisted workflow states before rolling back.

### 26.8 Maintenance

After GA, monitor issues, issue patches as needed, and update the support matrix. Announce deprecation dates for legacy language constructs if applicable.

## 27. Self-check questions

1. What is a release schedule, and why does a DSL platform need a clear one?
2. How do fixed cadence, release train, and continuous delivery differ?
3. Distinguish release, deployment, rollout, promotion, and rollback.
4. What are the main stages of a release lifecycle?
5. How should planning define scope, dependencies, and owners?
6. What information should a release calendar contain beyond release dates?
7. How do product version, language version, runtime API level, and plugin API level differ?
8. How does SemVer classify breaking, feature, and patch changes?
9. What are the purposes of feature freeze and code freeze?
10. How do release branches and tags support releasing?
11. How should release gates verify functional, test, compatibility, security, and operational readiness?
12. How do release candidates and beta programs reduce risk?
13. Why must compiler, runtime, plugin SDK, and editor releases be coordinated?
14. How should deprecation and migration windows be scheduled?
15. Which changes must release notes highlight?
16. How do canary and progressive rollouts operate?
17. Which metrics must be tracked post-release?
18. When should you roll back vs. forward fix?
19. What minimum controls must a hotfix maintain?
20. How do support windows and end-of-life policies affect users?
21. Which metrics evaluate whether a cadence fits?
22. What exit criteria should a release plan include?

A release schedule turns delivering DSL versions to users into a predictable, coordinated process. When scope, dependencies, versioning, freezes, release gates, migrations, rollouts, rollbacks, and support windows are clearly planned, teams can ship regularly while protecting compatibility, data, and platform reliability.
