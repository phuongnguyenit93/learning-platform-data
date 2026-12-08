# Release and Rollback

## 1. What Are Release and Rollback in DSLs?

A **release** is the process of delivering a version of a DSL, compiler, runtime, plugin, artifact, or DSL-powered application to users or operating environments. A **rollback** is the process of reverting the system to a previous release state or restoring affected components when a new version causes failures.

In a Domain-Specific Language (DSL) ecosystem, a release typically spans multiple components with independent versions and lifecycles:

- Language specification and language version.
- Compiler, parser, optimizer, and code generator.
- Runtime, virtual machine, and standard library.
- Artifact format, bytecode, or intermediate representation.
- Plugin API, language server, and IDE extensions.
- Query engine, workflow engine, and connectors.
- Schemas, migrations, and configurations.
- Packages, dependencies, and deployment bundles.

A release can change syntax, semantics, APIs, artifact formats, or execution behavior. Thus, releasing a DSL is more than packaging binaries—you must guarantee that source, compilers, runtimes, artifacts, schemas, and deployment environments align with published contracts.

Likewise, rollback is rarely as simple as reinstalling old binaries. The new release may have altered database schemas, written records in a new format, spawned new workflow instances, or triggered external side effects. Safe rollback must account for every piece of state touched by the release.

## 2. Goals of a Release Process

A sound release process ensures you:

1. Produce artifacts with verifiable identities and provenance.
2. Confirm exact source revisions, compilers, and dependencies.
3. Validate compatibility across compilers, runtimes, and artifacts.
4. Ship documentation, migrations, and release notes together.
5. Roll out incrementally to bound blast radius.
6. Detect failures early via health checks and telemetry.
7. Preserve a viable path back to a stable version when needed.
8. Protect data and running workflows during upgrades.
9. Record who released, which artifacts deployed, and what resulted.
10. Maintain a repeatable, verifiable workflow.

A successful release is not merely a deployment command exiting with code `0`. The system must behave as intended, preserve data integrity, and leave connected components in compatible states.

## 3. Distinguishing Release, Deployment, and Rollout

These terms are often conflated:

| Concept | Meaning |
|---|---|
| Release | Building and publishing a consumable version |
| Deployment | Delivering artifacts and configs to an environment |
| Rollout | Expanding adoption of the new version by cohort or percentage |
| Rollback | Reverting to a prior version or operating state |
| Roll forward | Fixing defects with a newer release rather than reverting |

An artifact may be released without yet deploying to production. A deployment might update a single canary instance. A rollout can progress for hours after a release is published.

Separating these concepts clarifies exact control points and required evidence.

## 4. Release Units and Compatibility Boundaries

Before releasing, identify what belongs to the release unit:

- Compiler distribution.
- Runtime image or package.
- Language server and plugins.
- Standard library.
- DSL source or compiled artifacts.
- Schema migrations.
- Configuration and deployment manifests.
- Connectors or adapters.

Components do not require matching version numbers. A project might pair compiler `4.2`, language version `3`, artifact format `2`, and runtime `5.0`.

### 4.1. Compatibility Matrix

A compatibility matrix defines supported combinations:

| Compiler | Language version | Artifact format | Runtime |
|---|---|---|---|
| 4.2 | 2, 3 | 2 | 4.8, 5.0 |
| 5.0 | 3, 4 | 3 | 5.0, 5.1 |

This table is illustrative. Real matrices must document minor/patch ranges, platforms, ABIs, and capabilities wherever they affect compatibility.

### 4.2. Compatibility Checks

Pipelines must validate project manifests against the matrix. If the compiler emits an artifact format unsupported by the target runtime, block the release before deployment.

Never infer compatibility solely from version numbers or assume newer runtimes support every legacy artifact automatically.

## 5. Versioning and Release Channels

A DSL project may adopt Semantic Versioning or a custom versioning policy.

Under SemVer:

- MAJOR signals incompatible changes.
- MINOR adds backward-compatible functionality.
- PATCH delivers compatible bug fixes.

Release channels may include:

- Development snapshots.
- Alpha or preview.
- Beta.
- Release candidate (RC).
- Stable or general availability (GA).
- Long-term support (LTS).

Each channel should publish its intent, stability level, support window, and upgrade path.

### 5.1. Language Version Independent of Compiler Version

A newer compiler can support multiple language versions. Source should declare its language version so semantics never shift silently upon compiler upgrades.

Example:

~~~yaml
project:
  compiler: 5.0.2
  languageVersion: 3
  artifactFormat: 3
  runtime: 5.1.0
~~~

### 5.2. Release Notes

Release notes should cover:

- New features.
- Bug fixes.
- Semantic changes.
- Deprecated and removed APIs.
- Compatibility changes.
- Security fixes.
- Migration instructions.
- Known issues.
- Runtime and platform support.

A behavioral change can impact existing programs even when source still compiles cleanly. Document semantic changes explicitly rather than listing only new APIs.

## 6. Release Pipelines

A typical release pipeline:

~~~mermaid
flowchart TD
    A["Source revision"] --> B["Build and resolve dependencies"]
    B --> C["Unit and conformance tests"]
    C --> D["Compatibility and security checks"]
    D --> E["Package immutable artifacts"]
    E --> F["Sign and record provenance"]
    F --> G["Deploy to staging"]
    G --> H["Integration and acceptance tests"]
    H --> I["Promote artifact to production"]
    I --> J["Observe rollout"]
    J --> K["Complete or rollback"]
~~~

Key stages:

1. Select a reviewed source revision.
2. Build with pinned toolchains and dependencies.
3. Run unit, integration, and conformance suites.
4. Check compatibility matrices.
5. Scan dependencies and artifacts per policy.
6. Package artifacts and compute checksums.
7. Sign artifacts or generate attestations as required.
8. Store manifests and provenance.
9. Deploy to staging.
10. Verify health, behavior, and migrations.
11. Promote verified artifacts to production.
12. Observe rollout and record outcomes.

### 6.1. Build Once, Promote the Same Artifact

Build artifacts once from a fixed source revision and promote that exact artifact through staging to production. Rebuilding per environment introduces drift from dependency resolution, timestamps, or toolchain differences.

Inject environment-specific configuration via deployment configs or secret managers without rebuilding application artifacts.

### 6.2. Immutable Artifacts

Once published, artifacts must be treated as immutable. Never overwrite content in place under the same version or tag. Publish a new version with a fresh identity whenever changes occur.

Immutability guarantees you know exactly which binary is running and makes rollbacks dependable.

## 7. Release Manifests and Provenance

A release manifest records the exact composition of a release:

~~~yaml
release:
  name: dsl-platform
  version: 5.0.2
  sourceRevision: 7f3a91c
  languageVersion: 3
  compilerVersion: 5.0.2
  runtimeVersion: 5.1.0
  artifactFormat: 3
  artifacts:
    - name: compiler
      digest: sha256:...
    - name: runtime
      digest: sha256:...
    - name: standard-library
      digest: sha256:...
~~~

Manifests let deployment tooling verify exact combinations and support auditing. Provenance adds details about source, builder, toolchain, dependencies, and build steps.

### 7.1. Checksums and Signatures

Checksums detect tampered or corrupted artifact contents. Signatures prove artifacts originated from a trusted publisher or signing identity.

Checksums alone do not prove trustworthiness; they only verify alignment with a known digest. Signatures also require validating trust chains and key lifecycles.

### 7.2. SBOM

A Software Bill of Materials lists dependencies inside an artifact, helping locate affected packages during security advisories and assess supply-chain risk.

## 8. Release Candidates and Staging

A release candidate is a build intended for release unless blocking defects emerge. Staging mirrors production closely enough to validate integrations and deployments.

Staging should verify:

- Artifact loading and clean startup.
- Compiler/runtime compatibility.
- Schema migrations.
- Plugin and connector integrations.
- Authentication and authorization.
- Query and workflow behavior.
- Resource limits and performance.
- Backup and restore procedures.
- Monitoring, alerts, and rollback paths.

Staging data must be governed carefully, avoiding production personal data unless strictly necessary.

### 8.1. Environment Parity

Staging and production should share artifact types, runtime families, configuration structures, and deployment mechanisms. Scale and secret differences may exist, provided they are documented.

### 8.2. Smoke Tests

Smoke tests are concise post-deployment checks:

- Service health endpoints.
- Loading the compiler/runtime.
- Compiling a sample DSL program.
- Executing a safe query or workflow.
- Verifying dependency connectivity.
- Confirming running version identities.

Smoke tests complement—but never replace—integration and acceptance suites.

## 9. Rollout Strategies

Replacing every instance at once is rarely ideal. Select a rollout strategy aligned with risk and disruption tolerance.

### 9.1. Rolling Deployment

Replaces instances or groups sequentially:

~~~text
Version A: [A] [A] [A] [A]
Step 1:    [B] [A] [A] [A]
Step 2:    [B] [B] [A] [A]
Step 3:    [B] [B] [B] [A]
Complete:  [B] [B] [B] [B]
~~~

Advantages:

- No need to double total capacity.
- Maintains service availability during upgrades.
- Easy to halt mid-rollout if errors emerge.

Trade-offs:

- Two versions run concurrently.
- Messages and artifacts must stay cross-version compatible.
- Sessions and workflow state require proper handling.

### 9.2. Blue-Green Deployment

Blue-green maintains two parallel environments:

- Blue: currently serving live traffic.
- Green: newly deployed and verified version.

Once green meets readiness gates, traffic cuts over to green. If failures appear, traffic switches back to blue.

Advantages include fast cutover and relatively clear traffic rollback. Trade-offs include provisioning dual capacity and managing data/schema compatibility across the cutover.

### 9.3. Canary Releases

Canary releases direct a small slice of traffic or users to the new version:

~~~text
Initial:  99% old / 1% new
Stage 2:  90% old / 10% new
Stage 3:  50% old / 50% new
Complete: 0% old / 100% new
~~~

Percentages are illustrative. Canaries require representative traffic and sensitive metrics to catch regressions. Tiny or atypical canary cohorts fail to represent production behavior.

### 9.4. Feature Flags

Feature flags toggle new behaviors per tenant, user, or environment without deploying new binaries.

Flags require:

- An owner.
- A default state.
- A scope.
- An expiration or review date.
- Change auditing.
- A rollback action.

Feature flags do not replace versioning. New code ships in the binary while behavioral activation stays gated by the flag.

## 10. Release Gates and Progression Criteria

Release gates define conditions that must pass before advancing to the next stage.

Example:

| Gate | Evidence |
|---|---|
| Build | Artifact digest and source revision |
| Test | Unit, conformance, and integration results |
| Compatibility | Matrix check passes |
| Security | Dependency scans and policy checks |
| Staging | Smoke and acceptance tests |
| Canary | Error rates, latency, and saturation within limits |
| Completion | All instances report target release identity |

### 10.1. Health Metrics

Monitor:

- Request success/error rates.
- Latency p50/p95/p99.
- CPU, memory, and GC behavior.
- Queue depth and worker saturation.
- Database connections and query latency.
- Workflow failure/retry rates.
- Compilation failure rates.
- Plugin crashes or language server errors.
- Key business metrics.

### 10.2. Abort Conditions

Define stop conditions before rollout begins:

- Error rates exceed thresholds.
- Latency or resource usage breaches budgets.
- Data integrity checks fail.
- Workflow side effects duplicate.
- Security policies fail to enforce.
- Health checks flap or turn unstable.

Thresholds must reflect baselines and service risk. Never wait until a major outage to decide when to halt a rollout.

## 11. Database and Schema Migrations During Releases

Schema migrations are a primary reason rollbacks become difficult. Older application versions may fail to read schemas modified by newer versions.

Schema changes include:

- Adding or deleting fields.
- Changing types.
- Adding constraints.
- Modifying indexes.
- Altering relationships.
- Updating enums or statuses.
- Converting stored data.

### 11.1. Expand-and-Contract

A standard phased workflow:

1. Expand: add new fields or structures without breaking old code.
2. Deploy code capable of reading both old and new schemas.
3. Migrate data in checkpointed batches.
4. Switch writers to the new structure.
5. Confirm zero consumers rely on old structures.
6. Contract: drop old structures in a subsequent release.

For instance, renaming `customerName` to `displayName` proceeds by adding `displayName`, running controlled dual-read/dual-write, backfilling, migrating consumers, and dropping `customerName` last.

### 11.2. Backward-Compatible Migrations

Backward-compatible migrations allow old and new code to run concurrently during rollout—critical for rolling deployments.

### 11.3. Destructive Migrations

Dropping columns, incompatible type narrowing, or purging data may be irreversible. Protect these with backups, verification, waiting periods, and separate dedicated releases.

### 11.4. Data Migration Checkpoints

Large migrations should persist progress, processed counts, errors, and checkpoints to resume cleanly after interruptions, paired with idempotency so records are never converted twice.

## 12. Application Rollback vs. Data Rollback

Application rollback reverts binaries or configurations to an earlier version. Data rollback reverts databases or persistent state to an earlier state.

The two are not equivalent:

- Old binaries may fail to read new schemas.
- Database rollbacks can destroy records written post-deployment.
- Workflow states may have advanced several steps.
- External side effects cannot undo automatically.

Before releasing, define rollback scope:

1. Revert traffic or application artifacts only?
2. Revert configurations too?
3. Keep expanded schemas compatible in place?
4. Restore from backups?
5. Trigger compensating actions externally?

### 12.1. Prefer Roll-Forward When Data Cannot Roll Back Safely

When schemas or data changed irreversibly, shipping a rapid targeted fix forward is often safer than restoring old database backups.

Roll-forward requires fast patch builds, focused verification, and controlled deployment.

### 12.2. Restoring from Backups

Database restores risk discarding valid transactions committed after the backup. Account for recovery point objective (RPO), recovery time objective (RTO), log replay, and in-flight transactions.

Never treat a backup as proof of recoverability until restoration has been tested.

## 13. Rollback Plans

Prepare a rollback plan before every deployment:

- Rollback triggers.
- Latest known-good stable version.
- Artifact identities and digests.
- Commands or procedures to shift traffic.
- Compatible configurations.
- Schema compatibility posture.
- Handling for active sessions and running workflows.
- Data recovery or compensation steps.
- Owners and escalation channels.
- Post-rollback smoke tests.

### 13.1. Rollback Decisions

Not every defect warrants a full rollback. Minor issues may resolve via feature flags or config adjustments. Data corruption, security breaches, or widespread outages warrant halting traffic and rolling back immediately.

Base decisions on impact, remediability, reversibility, and risk of compounding damage.

### 13.2. Rollback Rehearsal

Rehearse rollbacks in staging or test environments to measure recovery time and catch missing steps. Unrehearsed runbooks frequently hide flawed assumptions.

## 14. Rollback in Rolling and Blue-Green Deployments

### 14.1. Rolling Rollback

New instances can be replaced by old images in batches. Confirm beforehand that the old version still tolerates database schemas and messages produced by the new version.

### 14.2. Blue-Green Switchback

If blue stays intact and schemas remain compatible, traffic shifts straight back to blue. If green wrote incompatible formats blue cannot read, switching back causes failures.

### 14.3. Canary Abort

Halt traffic expansion and shift the test cohort back to the baseline version. Determine how requests or workflows already initiated on the canary will complete.

## 15. Active Workflows and Running Jobs

Workflow DSLs spawn instances lasting minutes, days, or months. When releasing new runtimes or definitions, decide which semantics existing instances follow.

Strategies:

- Pin instances to the definition version that launched them.
- Route only new instances to the new definition.
- Migrate instances at safe checkpoints.
- Cancel instances and run compensation.

### 15.1. Definition Versions

Each workflow instance should record its definition version, artifact identity, and required runtime contract for accurate replay and debugging.

### 15.2. In-Flight Compatibility

New runtimes may need to read legacy state formats. Otherwise, migrate state explicitly or keep legacy workers running until old instances drain.

### 15.3. Side Effects

Reverting binaries never reverses completed payments, emails, shipments, or external API calls. Workflows rely on idempotency, compensation, and auditing to reconcile completed actions.

### 15.4. Pause and Drain

Before shutting down old workers, stop accepting new tasks and allow active tasks to finish within a deadline. Long-running tasks require checkpoints or safe handoffs.

## 16. Artifacts, Packages, and Caches During Rollback

Artifact rollbacks must pinpoint exact versions of:

- Compiler/runtime packages.
- DSL bundles.
- Plugins.
- Dependency lockfiles.
- Configuration snapshots.
- Schema or migration versions.

Registries should retain immutable artifacts per retention policies. Never overwrite old release tags with new contents.

Caches also require attention:

- Compiled plan caches.
- Query result caches.
- Schema metadata caches.
- Plugin caches.

Post-rollback, caches populated by the newer version may be incompatible. Version cache keys or invalidate caches cleanly.

## 17. Configuration and Secret Compatibility

Configurations change keys, defaults, and semantics across releases.

Example:

~~~yaml
runtime:
  executionTimeoutSeconds: 30
~~~

If a new release lowers the default to 10 seconds, behavior shifts even with unchanged configs.

Releases should:

- Version configuration schemas.
- Validate configs before rollout.
- Call out default changes explicitly.
- Support aliases or migrations for deprecated keys.
- Keep secrets outside artifacts and source control.
- Ensure rollback versions can read active configurations.

## 18. Releases for Compilers, Runtimes, and Plugins

Each artifact class carries distinct release concerns:

### 18.1. Compiler

- Language version support.
- Source compatibility.
- Diagnostic changes.
- Artifact formats.
- Reproducible builds.
- Compiler regression corpora.

### 18.2. Runtime

- Artifact compatibility.
- ABI and standard library.
- Performance regressions.
- Resource behavior.
- State persistence.
- Security policies.

### 18.3. Plugins and Language Servers

- IDE compatibility.
- LSP capabilities.
- Plugin API versions.
- Dependencies and permissions.
- Formatter stability.
- Diagnostic parity with the compiler.

Components may release on independent cadences, provided compatibility matrices and release manifests specify supported combinations.

## 19. Security and Supply Chain in Releases

Release pipelines hold access to source, signing keys, registries, and deployment credentials, forming a critical security boundary.

Controls should cover:

- Protected source branches and reviews.
- Dependency pinning and checksums.
- Isolated build runners.
- Secret managers for credentials.
- Artifact signing.
- Provenance and SBOMs.
- Registry access controls.
- Least-privilege deployment identities.
- Audit trails for release actions.

### 19.1. Signing Keys

Protect signing keys with strict access scopes and rotation/revocation procedures. Never store private keys inside source or artifacts.

### 19.2. Artifact Verification

Runtimes or deployment systems should verify digests/signatures per policy before loading artifacts, aborting execution if verification fails.

### 19.3. Rollback and Vulnerabilities

Older versions may carry known vulnerabilities. Evaluate security exposure before reverting; hotfixes or rolling forward may be safer than re-exposing exploitable flaws.

## 20. Post-Release Observability

After deploying, verify which version is live and whether behavior shifted.

Useful telemetry:

- Release IDs and artifact digests.
- Compiler/runtime versions.
- Language and artifact format versions.
- Deployment environment.
- Error rates and exception types.
- Latency and throughput.
- Resource utilization.
- Migration progress.
- Workflow states and retries.
- Business outcomes.

### 20.1. Correlation

Tag logs, traces, and metrics with release identities or deployment revisions to compare pre- and post-rollout behavior.

### 20.2. Business Metrics

Services can pass HTTP 200 health checks while producing wrong business results. Track processed orders, query result counts, or workflow completions to catch semantic regressions.

### 20.3. Alerts

Bind alerts to explicit thresholds and owners without generating unactionable noise. Release dashboards should surface versions, rollout progress, and abort criteria.

## 21. Release Runbooks

Runbooks codify concrete operational steps:

~~~text
Release:
  1. Verify source revision and release manifest.
  2. Verify artifact digest and signature.
  3. Confirm compatibility matrix.
  4. Confirm backup and migration readiness.
  5. Deploy to staging.
  6. Run smoke and acceptance tests.
  7. Start canary rollout.
  8. Observe release metrics for the agreed window.
  9. Continue rollout if gates pass.
  10. Stop or rollback if abort condition is reached.
  11. Record final deployment identity and result.
~~~

Runbooks must specify:

- Preconditions.
- Exact commands or actions.
- Expected outcomes.
- Timeouts.
- Failure paths.
- Rollback paths.
- Owners and escalation contacts.

## 22. Testing Releases and Rollbacks

Release testing should verify:

- Build and packaging integrity.
- Compatibility matrix coverage.
- Conformance and regression suites.
- Security scans.
- Staging smoke tests.
- Migration tests.
- Deployment integration.
- Canary/health checks.
- Rollback rehearsals.

### 22.1. Rollback Tests

A rollback test can:

1. Deploy version A.
2. Record artifact, schema, and config states.
3. Deploy version B.
4. Generate records and workflow state using B.
5. Shift traffic back to A.
6. Confirm A reads required state cleanly.
7. Validate business invariants.
8. Measure recovery time.

If A cannot read data written by B, revise the migration strategy or plan roll-forward recovery.

### 22.2. Fault Injection

Simulate network drops, worker crashes, interrupted migrations, or unavailable dependencies in test environments to verify deployment and recovery resilience.

### 22.3. Restore Tests

Test restoring backups and replaying logs to prove data, schemas, artifact references, and workflow states recover within RPO/RTO targets.

## 23. Release Decisions and Go/No-Go

Before broad rollouts, teams may hold go/no-go reviews evaluating:

- Test gates.
- Compatibility.
- Security findings.
- Migration readiness.
- Capacity.
- Rollback readiness.
- Known issues.
- Owner and support coverage.

Go/no-go decisions should rest on concrete evidence and explicitly accepted risks rather than intuition.

When a gate fails, options include:

- Halting the release.
- Releasing with feature flags disabled.
- Limiting rollout to a narrow cohort.
- Fixing defects and cutting a new release candidate.
- Accepting conditional risk with an owner and expiry.

## 24. Release Records and Audits

Post-release, record:

- Release version.
- Source revision.
- Artifact digests.
- Compiler/runtime versions.
- Dependency lockfile identity.
- SBOM/provenance references.
- Test outcomes.
- Migration versions.
- Deployment targets.
- Rollout timelines.
- Operator/approver identities per policy.
- Incident or rollback records if applicable.

Release records enable incident forensics, build reproduction, and rapid identification of vulnerable artifacts requiring revocation.

## 25. Common Mistakes

### Rebuilding Artifacts per Environment

Staging and production end up running different bits. Build once and promote the same artifact.

### Using Mutable Tags

Overwriting release tags obscures which binary actually deployed. Use immutable artifact identities and digests.

### Rolling Back Applications Only

Schema or data shifts break older binaries. Design schema and workflow compatibility ahead of release.

### Ignoring Active Workflows

Old instances encounter incompatible runtimes or state formats. Version definitions and test in-flight executions.

### Lacking Abort Conditions

Rollouts continue despite rising errors or latency. Define thresholds beforehand.

### Treating Health Checks as Sufficient

Endpoints return HTTP 200 while producing corrupt business outcomes. Monitor semantic and business metrics.

### Unrehearsed Rollbacks

Runbooks omit steps or rely on unavailable permissions. Rehearse in staging environments.

### Restoring Backups Without Accounting for New Data

Restores erase legitimate transactions committed post-backup. Account for RPO, log replay, and compensation.

### Rolling Back to Vulnerable Versions

Older releases may contain known security holes. Weigh security risk and prefer rolling forward when warranted.

### Missing Release Identities

Incidents cannot be traced to specific artifacts. Tag telemetry with release IDs and digests.

## 26. Release and Rollback Process

An end-to-end process:

1. **Define release scope.** Which compiler, runtime, language, artifact, schema, and plugin components changed?
2. **Lock versions and support matrix.** Confirm compatible combinations.
3. **Build immutable artifacts.** Pin source, toolchains, and dependencies.
4. **Run release tests.** Conformance, regression, security, and compatibility.
5. **Generate manifests and provenance.** Record digests, versions, and build origins.
6. **Deploy to staging.** Validate integrations and migrations.
7. **Prepare rollback.** Identify old artifacts, schema strategies, and recovery paths.
8. **Start rollout.** Choose canary, rolling, or blue-green based on risk.
9. **Monitor gates.** Watch health, business, latency, and resource metrics.
10. **Advance or halt.** Stop rollout immediately when abort conditions trigger.
11. **Roll back or roll forward.** Pick the path avoiding data loss and compounded risk.
12. **Verify final state.** Run smoke tests, business invariants, and version identity checks.
13. **Persist release records.** Archive outcomes, incidents, and follow-up actions.

## 27. End-to-End Example: Releasing a New Compiler and Runtime

Suppose a system currently runs compiler `4.2`, runtime `5.0`, language version `3`, and artifact format `2`. The new release ships compiler `5.0`, runtime `5.1`, and artifact format `3`.

### 27.1. Compatibility Planning

- Compiler `5.0` retains support for language version `3`.
- Runtime `5.1` supports artifact formats `2` and `3`.
- Runtime `5.0` supports only format `2`.
- Active workflow instances currently run on runtime `5.0`.

### 27.2. Build and Verify

1. Build compiler/runtime from the reviewed source revision.
2. Run the conformance suite for language version `3`.
3. Compile the source corpus and verify diagnostics.
4. Emit artifact format `3`.
5. Verify runtime `5.1` loads new artifacts.
6. Verify runtime `5.1` still loads artifact format `2`.
7. Sign artifacts and generate the release manifest.

### 27.3. Deployment

1. Deploy runtime `5.1` to staging.
2. Run both artifact formats `2` and `3`.
3. Verify legacy workflow instances.
4. Deploy canary to a subset of workers.
5. Monitor errors, latency, queues, and workflow completions.
6. Expand rollout once gates pass.

### 27.4. Rollback Scenario

Suppose the canary exposes a defect handling a new instruction, halting runtime `5.1` rollout.

- If no format-`3` artifacts or incompatible new state were written yet, workers can revert to runtime `5.0`.
- If runtime `5.1` already persisted incompatible state, keep new workers dedicated to those instances or run state migrations.
- If external side effects occurred, verify idempotency and compensation.
- Post-rollback, run smoke tests with format-`2` artifacts and confirm workflow completion.

### 27.5. Release Record

Record release ID, digests, upgraded worker count, rollout halt timestamp, detected defect, workflow state, and remediation decision. Once fixed, cut a fresh release candidate and re-run relevant gates.

## 28. Sample Release Checklist

~~~markdown
# Release checklist

## Identity
- [ ] Source revision is fixed.
- [ ] Compiler/runtime versions are recorded.
- [ ] Artifact digests are recorded.
- [ ] Compatibility matrix passes.

## Verification
- [ ] Unit and conformance tests pass.
- [ ] Integration and acceptance tests pass.
- [ ] Security and dependency checks pass.
- [ ] Performance baseline is within agreed limits.

## Data and state
- [ ] Schema migration is reviewed.
- [ ] Backup/restore path is known.
- [ ] In-flight workflows are covered.
- [ ] External side effects have recovery strategy.

## Deployment
- [ ] Staging smoke test passes.
- [ ] Rollout strategy and abort conditions are defined.
- [ ] Monitoring and owners are available.
- [ ] Rollback or roll-forward runbook is ready.

## Completion
- [ ] Business invariants are verified.
- [ ] Release record is saved.
- [ ] Known issues and follow-up actions are recorded.
~~~

Checklists aid coordination without replacing contextual testing and judgment.

## 29. Conclusion

Release and rollback are two halves of one change-management workflow. Releases produce artifacts with clear identities, verify compatibility, run tests, deploy systematically, and monitor live behavior. Rollbacks account for applications, configurations, schemas, data, artifacts, caches, and running workflows.

In DSLs, primary risks cluster at boundaries among language versions, compilers, artifact formats, and runtimes. A new compiler may succeed while emitting artifacts incompatible with older runtimes; a migration may alter schemas so older binaries break; a workflow may have emitted irreversible external side effects. Consequently, compatibility matrices, immutable artifacts, manifests, migration strategies, and rollback rehearsals are foundational elements of release design.

Establish abort conditions and recovery paths prior to rollout, leverage canary or rolling deployments as warranted, track both technical health and business invariants, and archive release identities alongside outcomes. Whenever rolling back data is unsafe, rolling forward with a verified patch is often the sounder path. Rehearsed, evidence-driven processes keep DSL releases controlled, recoveries swift, and running programs protected.
