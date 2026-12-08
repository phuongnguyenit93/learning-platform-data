# Release Pipeline

In a project using a DSL (Domain-Specific Language), taking changes from source code to target usage environments requires a repeatable and controllable process. A **release pipeline** is an automated sequence of steps that validates, packages, versions, and delivers artifacts of a DSL or DSL-generated application to deployment environments.

A release pipeline does more than run a build command. It defines what inputs constitute a release, what conditions must pass before proceeding, which artifacts are produced, how artifacts are versioned, who or what systems are authorized to approve, how deployments occur, and how recovery works when incidents happen.

For DSL projects, the pipeline must also manage specialized components such as grammars, metamodels, compilers, generators, runtime libraries, generated sources, configuration schemas, and workflow files. A small change in a grammar can affect the parser, existing DSL data, and generated target code. Therefore, the pipeline must govern both the tools that build the DSL and the products generated from the DSL.

## 1. What Is a Release Pipeline?

A release pipeline is a workflow made up of dependent stages and jobs. Each stage takes inputs, performs a group of tasks, produces outputs, and only allows the next step to proceed when conditions are met.

A general pipeline:

```text
Commit / Tag / Release request
             |
             v
      Checkout source
             |
             v
      Resolve dependencies
             |
             v
      Build DSL toolchain
             |
             v
      Validate and test
             |
             v
      Package artifacts
             |
             v
      Sign and publish candidate
             |
             v
      Deploy to staging
             |
             v
      Verify and approve
             |
             v
      Promote to production
             |
             v
      Monitor / rollback
```

Specific stages depend on the product. A DSL used solely to generate configuration might not need runtime deployment; a DSL generating applications may need to compile and test generated code; a DSL framework needs to release parsers, editor plugins, and runtime libraries.

### 1.1. Build Pipeline vs. Release Pipeline

A build pipeline focuses on producing and verifying outputs from source. A release pipeline additionally covers versioning, packaging, signing, storage, approval, promotion, and deployment of artifacts. Many organizations combine both processes into one pipeline with distinct build and release stages.

### 1.2. CI and CD

Continuous Integration (CI) typically runs on commits or pull requests to catch errors early. Continuous Delivery/Deployment (CD) continues by moving verified artifacts to target environments. Continuous Delivery retains an approval step before production; Continuous Deployment can deploy automatically when all policies pass.

### 1.3. Pipelines Do Not Replace Release Policy

A pipeline enforces defined rules. Release policies must still govern versioning, testing rigor, approvals, security, compatibility, and rollback criteria. A green pipeline alone does not prove a product meets business objectives.

## 2. Artifacts in a DSL Project

Before designing a pipeline, identify exactly what is being released. A DSL project can produce many kinds of artifacts:

| Artifact | Example |
|---|---|
| DSL source package | `.dsl` files, schemas, and module definitions |
| Grammar/tooling | Parser, compiler, validator, and language server |
| Runtime library | Libraries supporting DSL execution |
| Generated source | Java, Kotlin, TypeScript, or other target code |
| Compiled output | Bytecode, binaries, or executable packages |
| Configuration bundle | Resolved and validated configuration |
| Deployment package | Container image, chart, or deployment manifest |
| Editor extension | Eclipse plugin, VS Code extension, or language tooling |
| Documentation | Reference docs, migration guides, and release notes |
| SBOM/provenance | Component inventory and build origin |

### 2.1. Distinguishing Source and Generated Artifacts

Generated source is an output of the generator and should not be treated as the source of truth if it can be regenerated from the DSL and toolchain. The pipeline must clearly record source revision, compiler/generator version, and configuration used to produce outputs.

### 2.2. A Release Can Contain Multiple Artifacts

Parsers/compilers and runtime libraries may need synchronized releases. Editor plugins can depend on language server versions. If artifacts are incompatible, the pipeline must bundle them as a release set or publish a compatibility matrix.

### 2.3. Immutable Artifacts

Once created and verified, artifacts should be treated as immutable. Do not rebuild a different package under the same version after promotion. If fixes are needed, create a new build/release with a new identifier.

## 3. Pipeline Triggers

Pipelines can start from many events:

- Pull requests or merges into the main branch.
- Commits to a release branch.
- Creating a version tag such as `v2.4.0`.
- Creating a release candidate.
- Manual release commands from authorized users.
- Scheduled triggers for nightly or snapshot builds.
- Dependency/toolchain update events.

### 3.1. Pull Request Pipelines

Pull request pipelines typically run fast checks: formatting, compilation, unit tests, parser fixtures, validation tests, and compatibility checks. They catch issues before code is merged.

### 3.2. Main Branch Pipelines

After merging to the main branch, pipelines can produce snapshot artifacts or candidate builds. Snapshots are not necessarily official user-facing releases.

### 3.3. Tag-Based Releases

Tags identify the release source revision. The pipeline must verify that the tag is valid, the version in the tag matches metadata, and the tagged commit lies in the history of an authorized release branch.

### 3.4. Manual Release Triggers

Manual triggers are useful when selecting a release candidate or performing maintenance. However, the triggerer should not be allowed to arbitrarily modify source, version, or input artifacts after the pipeline starts.

### 3.5. Avoiding Trigger Loops

Pipelines may commit version files or update release metadata. Avoid bot-created commits unintentionally triggering another release pipeline. Use commit conventions, path filters, or trigger rules.

## 4. Core Stages

Pipelines should be divided into stages along clear goals and control boundaries.

### 4.1. Checkout and Revision Identification

The pipeline fetches source code from a specific revision. Record commit SHA, tag, branch, submodule revisions, and working tree state if any.

### 4.2. Dependency Resolution

Dependencies must be fetched from trusted repositories at locked versions. For DSLs, dependencies can include Xtext/EMF, parser generators, runtimes, plugins, target SDKs, and code generation libraries.

### 4.3. Building the Toolchain

Build compilers, parsers, generators, runtimes, and tooling. If grammars or metamodels change, the pipeline can run workflow generation before compiling dependent modules.

### 4.4. Validating DSL Sources

Parse and validate DSL fixtures or sample projects. Check syntax, linking, type constraints, schemas, and domain rules.

### 4.5. Testing Generated Output

If the DSL generates code or config, the pipeline should compile, validate, or run tests against the output. Testing the generator alone is insufficient to prove target artifacts are usable.

### 4.6. Packaging

Package verified artifacts, version metadata, documentation, and dependency manifests. Packages must have stable structure and naming.

### 4.7. Signing and Publishing Candidates

Artifacts can be digitally signed and pushed to an artifact repository in a candidate state. Repository access permissions should be scoped to the pipeline identity.

### 4.8. Deploying and Verifying

Candidates are deployed to staging or test environments. The pipeline runs smoke tests, health checks, and compatibility checks before permitting promotion.

### 4.9. Promotion

Promotion advances the exact verified artifact to the next environment. Do not rebuild from source during promotion if the goal is to guarantee production artifacts match those tested in staging.

## 5. Dedicated Pipelines for DSLs and Code Generation

DSL pipelines must control the dependency chain across language definitions, toolchains, and outputs.

```text
Grammar / Metamodel / Generator templates
                  |
                  v
           Generate tooling
                  |
                  v
           Compile toolchain
                  |
                  v
             Parse DSL files
                  |
                  v
         Resolve and validate model
                  |
                  v
          Generate target artifacts
                  |
                  v
        Compile / validate generated output
                  |
                  v
           Package release set
```

### 5.1. Grammar Generation

In frameworks like Xtext, grammars and MWE2 configurations generate parsers, metamodels, and language infrastructure. The pipeline must run the right workflow using pinned toolchain versions.

### 5.2. Model Compatibility

Grammar changes can alter metamodels or semantics. If users have existing DSL sources, the pipeline should test representative fixtures and required migrations.

### 5.3. Validating Generated Code

Generated source must be compiled by the appropriate target compiler. If the generator emits SQL, validate or run it against a test database. If it emits deployment configs, validate against the deployment platform's schema.

### 5.4. Reproducible Generation

Identical sources, dependencies, and configurations must produce equivalent outputs. Pipelines can diff generated outputs against saved outputs or run generators twice under identical conditions to detect non-determinism.

### 5.5. Do Not Publish Artifacts When Source Validation Fails

If a DSL model fails parsing or validation, the pipeline must halt before packaging deployable artifacts. Warnings require clear policies specifying which warnings permit release and which must be resolved.

## 6. Testing Strategy in Release Pipelines

Test layers should be ordered by cost and coverage.

| Test layer | Goal | Example |
|---|---|---|
| Static checks | Verify source structure | Formatting, linting, dependency policies |
| Unit tests | Verify small logic units | Scope resolver, type checker, generator helpers |
| Parser tests | Verify syntax | Valid and invalid DSL fixtures |
| Semantic tests | Verify semantics | Linking, type rules, validation |
| Generator tests | Verify outputs | Golden files, deterministic outputs |
| Target compilation | Verify outputs build | Compile Java/Kotlin or validate SQL |
| Integration tests | Verify integrated components | DSL runtime with mock databases/services |
| End-to-end tests | Verify real flows | Build package and deploy to staging |
| Compatibility tests | Verify upgrades | Old DSL sources with new compiler |
| Security checks | Check supply chain risks | Dependency scan, secret scan, SBOM |

### 6.1. Run Fast Tests First, Heavy Tests Later

Linting and unit tests can run early. Integration, end-to-end, and compatibility matrices can run in later stages or under appropriate triggers. This lowers feedback latency while preserving release gates.

### 6.2. DSL Test Fixtures

Fixtures should represent realistic syntax: small files, multi-module projects, imports, symbol references, profiles, workflows, and error cases. Store fixtures alongside expected diagnostics or expected generated outputs.

### 6.3. Golden Tests

Golden tests compare generated outputs against expected files. When outputs change intentionally, reviewers can inspect diffs. Golden tests must avoid timestamps, absolute paths, or unstable collection ordering.

### 6.4. Compatibility Matrix

Newer compilers may need to read DSL sources authored in older versions. Test across multiple schema, runtime, or target compiler versions to define supported compatibility bounds.

### 6.5. Flaky Tests

Tests relying on networks, clocks, execution order, or shared resources can fail intermittently. Pipelines should isolate data, use fake clocks where appropriate, and track test retries separately; never silently ignore failures to make a release green.

## 7. Versioning and Release Candidates

Pipelines must cleanly identify builds and releases.

### 7.1. Semantic Versioning

For artifacts with public APIs, Semantic Versioning typically uses `MAJOR.MINOR.PATCH`:

- `MAJOR`: incompatible changes.
- `MINOR`: backward-compatible feature additions.
- `PATCH`: backward-compatible bug fixes.

For a DSL, the public API can encompass grammar, metamodel, built-in functions, runtime APIs, generated code contracts, and event/config schemas.

### 7.2. Pre-Release Versions

Release candidates or betas can use labels like `2.5.0-rc.1`. Pipelines must distinguish pre-releases from stable releases in repositories and deployment policies.

### 7.3. Synchronized Versioning Across Artifacts

Compilers, runtimes, and editor plugins can share a version or use independent versions paired with compatibility ranges. Either way, release metadata must indicate which version sets are compatible.

### 7.4. Build Numbers and Commit SHAs

Build numbers and commit SHAs trace artifacts back to source. They supplement user-facing versions without replacing version contracts.

### 7.5. Never Reuse Published Versions

Artifact repositories should reject overwriting existing coordinates/versions. If an artifact needs fixes, assign a new version or build identifier so audits and rollbacks identify artifacts unambiguously.

## 8. Artifact Repositories and Package Layout

Artifact repositories store packages produced by pipelines. These can be Maven repositories, container registries, package registries, object storage, or internal systems.

A release set may contain:

```text
release-2.5.0/
├── dsl-compiler-2.5.0.jar
├── dsl-runtime-2.5.0.jar
├── language-server-2.5.0.zip
├── editor-plugin-2.5.0.vsix
├── generated-app-template-2.5.0.zip
├── docs/
├── sbom.spdx.json
├── provenance.json
└── checksums.txt
```

This is an illustrative example; actual packages depend on product distribution.

### 8.1. Snapshot vs. Release Repositories

Snapshot repositories hold development or continuous build artifacts. Release repositories store immutable published versions. Never promote a snapshot directly to a stable release without producing an explicitly versioned candidate.

### 8.2. Checksums

Checksums detect corrupted or altered artifacts in transit. Pipelines should generate checksums for each file or package and verify them prior to deployment.

### 8.3. Retention Policies

Older artifacts may need retention per storage policies, audit requirements, and rollback needs. Deleting actively deployed artifacts or those needed for reproducibility can eliminate recovery paths.

### 8.4. Metadata

Every artifact should carry metadata for version, source revision, build ID, dependency set, target platform, and pipeline run. Metadata must be stored with the artifact or in a queryable provenance system.

## 9. Artifact Promotion Across Environments

Promotion moves a created and verified artifact to the next environment.

```text
Build candidate
      |
      v
Artifact repository
      |
      v
Deploy to test
      |
      v
Deploy same digest to staging
      |
      v
Approval / policy gate
      |
      v
Deploy same digest to production
```

### 9.1. Build Once, Promote Many

A vital principle is building an artifact once and promoting that exact artifact across environments. If staging and production use separately built artifacts, staging results no longer directly validate the production artifact.

### 9.2. Digests Over Mutable Tags

Container image tags like `latest` can point to different contents over time. Promotion should use immutable digests or repository-protected versions.

### 9.3. Environment-Specific Configuration

Application artifacts can be identical while runtime configurations differ. Environment configurations should be supplied via profiles/parameters/secrets securely and validated prior to deployment.

### 9.4. Approval Gates

Production promotion may require approvals, change window checks, backup confirmations, or policy scans. Gates must be enforced by the pipeline system rather than just written as notes in a release description.

### 9.5. Promotion Without Rebuilding

If deployment configuration changes are needed, the pipeline can emit a separate deployment manifest bound to the artifact digest. Never silently rebuild binaries due to an unrelated configuration change.

## 10. Approvals and Release Gates

A release gate is a condition that must be met before the pipeline continues.

Gates may include:

- All mandatory tests succeed.
- No vulnerabilities exceed policy thresholds.
- SBOM and provenance are generated.
- Artifacts are validly signed.
- Staging smoke tests pass.
- Database migrations are reviewed.
- Release notes and migration guides are ready.
- Authorization approval is granted.
- Change windows and deployment freezes are respected.

### 10.1. Automated Gates

Automated gates inspect machine-verifiable data such as test results, scan reports, checksums, signatures, policy evaluations, and health checks.

### 10.2. Manual Approvals

Manual approvals fit decisions needing human judgment, such as high-risk changes, major releases, or production deployments. Approvals must log the approver, timestamp, release ID, and reviewed context.

### 10.3. Separation of Duties

The person creating an artifact is not necessarily the person approving production. Separation of duties reduces the risk that a compromised account or pipeline can unilaterally author and deploy changes.

### 10.4. Avoid Manual Gate Bypasses

If an emergency bypass exists, it requires dedicated privileges, justification, auditing, and limited scope. Bypasses must not erase history or make the pipeline appear as though all checks passed.

## 11. Database Migrations and Schema Changes

DSL-generated applications may require database schema or infrastructure configuration changes. Migrations are a critical part of a release.

### 11.1. Expand-Contract

A safe strategy is:

1. Expand: add new columns or structures compatibly.
2. Deploy: release an application that works with both old and new schemas.
3. Migrate data: backfill data gradually.
4. Contract: remove old structures once no consumers depend on them.

### 11.2. Are Migrations Rollback-Safe?

Not every migration reverses safely, particularly when deleting data or changing semantics. Pipelines must classify reversible vs. irreversible migrations and prepare backup, forward-fix, or restore plans.

### 11.3. Testing Migrations

Run migrations against a temporary database containing representative schemas/data, measure execution duration, and verify the post-migration schema version.

### 11.4. Generated Migrations

If the DSL generates migrations, the pipeline must validate SQL, check dependency ordering, and avoid running destructive migrations merely because the generator emitted syntactically valid files.

## 12. Deployment Strategies

Pipelines can support multiple deployment strategies depending on availability needs and rollback capability.

| Strategy | How it works | Considerations |
|---|---|---|
| Recreate | Stop old version, then start new version | Incurs downtime |
| Rolling update | Replace instances in batches | Requires old/new compatibility during transition |
| Blue-green | Maintain two environments and switch traffic | Requires double capacity during transition |
| Canary | Shift a portion of traffic to the new version | Needs clear metrics and stop criteria |
| Shadow | Mirror traffic to observe without returning user responses | Must avoid side effects |

### 12.1. Rolling Deployment

Rolling deployments replace instances step-by-step. For DSL runtimes or APIs, old and new versions run concurrently for a period. Event schemas, database schemas, and APIs must therefore maintain temporary compatibility.

### 12.2. Blue-Green Deployment

Blue-green stands up a parallel environment, verifies health, and flips traffic. If errors occur, traffic can shift back to the old environment faster, provided data and side effects remain compatible.

### 12.3. Canary Release

Canary routes a small percentage of traffic to the new version. Pipelines or deployment controllers monitor error rates, latency, and business metrics; if thresholds breach, rollout stops or rolls back.

### 12.4. Feature Flags

Feature flags separate code deployment timing from feature activation timing. Flags require owners, expiry, and policies; stale flags should not persist indefinitely.

## 13. Rollback and Recovery

Rollback restores the system to a prior version or configuration after an incident. However, rollback is not always just redeploying an older image.

### 13.1. Application Rollback

If a new artifact fails while the database schema remains compatible, the previous artifact can be redeployed. Older artifacts must be retained and identified by version/digest.

### 13.2. Configuration Rollback

If an error stems from profiles or parameters, the previous configuration revision can be restored. Version configuration bundles and preserve provenance.

### 13.3. Database Rollback

Database rollbacks can lose data or be infeasible. Some changes require forward migrations or backup restores. Pipelines should distinguish code rollbacks from data rollbacks.

### 13.4. Compensation

In distributed workflows, committed transactions in external services cannot always be inverted. Compensating actions such as refunds, cancelling reservations, or issuing adjustment notifications may be required.

### 13.5. Recovery Plans

Release plans should designate owners, rollback triggers, decision criteria, recovery time objectives, and how stability is confirmed.

## 14. Pipeline and Supply Chain Security

Pipelines hold permissions to read source, fetch dependencies, sign artifacts, and deploy. They are therefore prime targets in the software supply chain.

### 14.1. Least Privilege

Each job should only receive required permissions. Build jobs do not need production deploy rights; deploy jobs do not need write access to source repositories.

### 14.2. Secret Management

Registry tokens, signing keys, and deployment credentials should come from secret managers or short-lived credential issuers. Never write secrets into sources, pipeline YAML, or logs.

### 14.3. Dependency Pinning

Pin dependency versions and verify download sources. In DSL toolchains, changing a parser generator or runtime version can alter outputs, so dependencies must be strictly controlled.

### 14.4. SBOM

A Software Bill of Materials lists libraries and components inside an artifact. SBOMs support vulnerability management, audits, and impact assessment when dependencies have flaws.

### 14.5. Artifact Signing

Signing artifacts verifies publisher origin and detects tampering. Signing keys must be protected, rotated, and audited; never place long-lived private keys in repositories.

### 14.6. Build Provenance

Provenance records source revision, builder identity, build parameters, dependencies, and artifact digests. It proves which source and workflow produced an artifact.

### 14.7. Isolated Build Environments

Builds should run in clean environments with restricted network and filesystem access. This reduces contamination from developer machines, unwanted dependencies, or injected scripts.

## 15. Reproducible Builds

Reproducible builds mean controlled identical inputs produce identical or equivalent artifacts per defined criteria.

Sources of divergence:

- Unpinned dependency versions.
- Timestamps embedded in archives.
- Workspace absolute paths.
- Non-deterministic file or map ordering.
- OS locale, timezone, or environment differences.
- Different compiler/generator versions.
- Undeclared environment variables.

### 15.1. Pin the Toolchain

Explicitly specify Java/JDK, compilers, generators, build plugins, runtimes, and target SDKs. Container images pinned by digest can stabilize environments.

### 15.2. Normalize Output

Generators should normalize line endings, encoding, file ordering, and timestamps where possible. Avoid embedding personal machine metadata into outputs.

### 15.3. Verify Reproducibility

Build twice in clean environments and compare digests. If they differ, the pipeline should help pinpoint which component introduces non-determinism.

### 15.4. Reproducibility vs. Provenance

Reproducible builds show outputs can be recreated; provenance records how a specific output was produced. Both mechanisms complement each other.

## 16. Release Notes and Migration Documentation

Artifacts are not the only deliverable of a release. Users need to know which changes impact DSL sources, APIs, and deployments.

Release notes typically include:

- New features.
- Bug fixes.
- Breaking changes.
- Grammar or metamodel changes.
- Runtime and generated code changes.
- Dependency/toolchain requirements.
- Migration steps and deprecation notices.
- Known issues and limitations.

### 16.1. DSL Migration Guides

When grammars or semantics change, migration guides should include before/after examples and how to convert DSL sources. If migration tools exist, pipelines can bundle them with the release.

### 16.2. Deprecation Policies

Deprecated APIs or syntax should have transition periods, clear warnings, and planned removal versions. Removals must be treated as compatibility changes.

### 16.3. Release Metadata

Attach release notes, documentation versions, source tags, and artifact links to release records so users retrieve matching documentation.

## 17. Pipeline Observability

Pipelines must expose enough data to show current progress, failure causes, and produced artifacts.

Useful metrics:

- Duration of each stage and total pipeline.
- Build/test/release success rates.
- Retry counts and flaky tests.
- Vulnerability counts by severity.
- Approval wait times.
- Deploy/rollback success rates.
- Lead time from commit to production.
- Artifact digests and release versions.

### 17.1. Structured Logs

Logs should include pipeline run ID, stage, job, commit SHA, artifact ID, and environment. Never log credentials or sensitive payloads.

### 17.2. Failure Classification

Distinguish source errors, dependency errors, infrastructure errors, test failures, policy rejections, and deployment errors. Specific diagnostics help teams address root causes.

### 17.3. Pipeline Dashboards

Release dashboards can show build, candidate, staging, approval, production, and rollback statuses. Avoid showing a single "green" status if required gates were skipped.

### 17.4. Audit Trails

Record who triggered, who approved, which artifact was deployed, when, and the outcome. Audit trails should be immutable or access-controlled to support investigations.

## 18. Declarative Pipeline Example

A deployment DSL might express a pipeline conceptually:

```text
pipeline releaseDsl {
    trigger on tag matching "v*"

    stage build {
        checkout source
        resolve dependencies locked
        generate language infrastructure
        compile toolchain
    }

    stage verify dependsOn build {
        run parser tests
        run semantic tests
        validate example projects
        generate target artifacts
        compile generated sources
    }

    stage package dependsOn verify {
        create compiler package
        create runtime package
        create language-server package
        generate sbom
        sign artifacts
        publish candidate
    }

    stage staging dependsOn package {
        deploy candidate to staging
        run smoke tests
        verify health
    }

    stage production dependsOn staging {
        require approval from release-managers
        promote same artifact digest
        deploy production
        monitor errorRate for 15m
    }
}
```

This syntax merely illustrates how components are described. Real DSLs must define stage types, dependencies, permissions, artifact references, secret handling, and execution conditions.

### 18.1. Stage Dependencies

`verify` runs only after `build`; `package` runs only after `verify`. Dependency graphs allow pipelines to run independent jobs concurrently while preserving mandatory ordering.

### 18.2. Artifact Handoffs

Outputs from `build` or `verify` should be saved as identifiable artifacts. The `package` stage consumes that exact artifact instead of re-running build commands against a different workspace state.

### 18.3. Approval Gates

The `production` stage requires approval from the `release-managers` group. The system must record the decision and bind it to the specific candidate.

### 18.4. Post-Deploy Verification

After deployment, the pipeline monitors health and metrics. If the error rate exceeds thresholds, it can halt the rollout or trigger a rollback according to configured policy.

## 19. Managing Pipelines as Code

Pipeline definitions should live alongside source or in version-controlled configuration repositories.

### 19.1. Reviewing Pipeline Changes

Pipeline edits can escalate permissions, remove gates, or alter artifact signing. Pipeline code therefore requires reviews similar to application code.

### 19.2. Reusable Templates

Teams can use shared templates for building, scanning, packaging, and deploying. Templates standardize policies but need versions and compatibility contracts.

### 19.3. Separating Policy from Implementation

Policies such as required approvals, allowed registries, and vulnerability thresholds can sit in a central governance layer. Repository pipelines reference policies rather than redefining them everywhere.

### 19.4. Testing Pipeline Definitions

Pipeline DSLs or YAML can be validated for syntax, schema, dependency graphs, and permissions before execution. Dry runs can visualize stage graphs and artifact flows.

## 20. Releasing Multiple Interdependent Components

A DSL system may release compiler, runtime, editor, and plugins simultaneously. These components may carry different dependency versions.

### 20.1. Release Trains

Release trains group components on a schedule or version set. For example, compiler 3.2 requires runtime 3.2 and language server 3.2.

### 20.2. Compatibility Matrices

A table can be published:

| Compiler | Runtime | Language server | Status |
|---|---|---|---|
| 3.2 | 3.2 | 3.2 | Supported |
| 3.2 | 3.1 | 3.2 | Unsupported |
| 3.1 | 3.2 | 3.1 | Supported only if compatibility contract allows |

### 20.3. Atomic Release Sets

If artifacts must deploy together, the pipeline can publish a release manifest containing all digests and versions. Deployment starts only once all components are ready.

### 20.4. Independent Versioning

If the runtime and editor have different lifecycles, they can be versioned independently. Compatibility ranges must be declared and supported combinations tested.

## 21. Release Pipelines for Configuration and Workflow DSLs

Not all DSLs generate applications. Some DSLs emit configurations, workflows, or policies loaded directly by a runtime.

### 21.1. Validating Configuration Bundles

Pipelines parse, resolve profiles, validate schemas, secret references, and cross-field constraints. Actual secret values may only resolve inside deployment environments, though reference structure and permissions must still be verified.

### 21.2. Workflow Definitions

Workflow DSLs can compile into state machines or deployment artifacts. Pipelines must validate transitions, event schemas, timeouts, retries, and compensation prior to publishing.

### 21.3. Policy DSLs

Policy DSLs can affect authorization or business decisions. Release gates may require policy tests, rule coverage checks, and additional approvals.

### 21.4. Do Not Execute Arbitrary Configurations During Build

If a DSL permits expressions or plugins, pipelines need sandboxing and permission limits. Validating a configuration file must never automatically execute side effects in live environments.

## 22. Disaster Recovery and Release Continuity

Pipelines and artifact repositories also need recovery plans.

### 22.1. Artifact Backups

Release artifacts, metadata, signatures, and provenance should be backed up per retention policies. Do not back up only source repositories.

### 22.2. Pipeline Recoverability

Pipeline definitions, reusable templates, runner images, and secret references must be recreatable. Credentials should never be backed up in plaintext.

### 22.3. Artifact Repository Outages

If a registry becomes unavailable, pipelines should pause promotion and retry per policy. Never deploy from temporary artifacts lacking checksums or provenance.

### 22.4. Release Freezes

During major incidents, organizations may freeze new releases while resolving the incident. Pipelines need controlled, audited freeze mechanisms.

## 23. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Rebuilding during promotion | Production artifact differs from tested artifact | Build once, promote by digest |
| Unpinned toolchain/dependencies | Outputs vary across builds | Pin versions and build environments |
| Testing compiler only, not generated output | Target code fails to compile or misbehaves | Add target compilation/integration tests |
| Publishing before validation | Faulty artifacts can be deployed | Gate validation before packaging/release |
| Using mutable versions | Cannot determine which artifact is deployed | Use immutable versions and digests |
| Secrets in pipeline files | Credentials may leak | Use secret managers and short-lived credentials |
| Single job with full privileges | Larger blast radius if pipeline is compromised | Least privilege and separation of duties |
| Missing provenance | Hard to trace artifact source and dependencies | Record build metadata and attestations |
| Ignoring migration compatibility | Old/new versions cannot coexist | Expand-contract and compatibility tests |
| Rollback only swaps image | Database/config remains in incompatible state | Complete rollback/forward-fix plan |
| Gates exist only in documentation | Pipeline still deploys when criteria fail | Enforce policies in pipeline |
| No post-deploy verification | Bugs found only after users report them | Health checks, metrics, and canary analysis |

## 24. Release Pipeline Design Principles

When designing a DSL release pipeline, apply these principles:

1. **Define artifacts explicitly.** Know exactly which compiler, runtime, generated output, and deployment package are released.
2. **Bind builds to source revisions.** Record commits, dependencies, toolchains, and build configurations.
3. **Separate build, verify, package, and deploy.** Each stage has clear inputs/outputs and success criteria.
4. **Test both the DSL and generated outputs.** A green parser does not guarantee valid target outputs.
5. **Use immutable artifacts.** Never overwrite published versions.
6. **Build once, promote many.** Carry the same digest through staging and production.
7. **Pin toolchains and dependencies.** Support reproducible builds.
8. **Enforce release gates.** Tests, security scans, signatures, approvals, and health checks must be enforced automatically or audited.
9. **Separate permissions and protect secrets.** Each job gets only required permissions.
10. **Version contracts.** Grammars, metamodels, runtime APIs, event/schemas, and generated code can all be public contracts.
11. **Prepare rollback and recovery.** Retain prior artifacts, understand migrations, and establish recovery criteria.
12. **Track provenance and SBOMs.** Trace origins and assess supply chain exposure.
13. **Observe pipelines and deployments.** Logs, metrics, traces, and audits must link to release IDs.
14. **Control pipeline changes.** Pipeline code and templates need review, testing, and versioning.
15. **Automate while keeping accountable decisions.** Approvals must involve the right people, exact artifacts, and clear records.

## 25. Conclusion

A release pipeline is a controlled workflow taking DSL sources and related artifacts from development to operational environments. For a DSL, the pipeline must build and verify grammars, metamodels, compilers, runtimes, editor tooling, as well as generated code or configuration bundles.

A reliable pipeline breaks work into clear stages, pins dependencies and toolchains, checks DSL semantics, verifies target outputs, packages immutable artifacts, signs and stores provenance, and promotes the exact same artifact across environments. Release gates, approvals, migration strategies, deployment verification, and rollbacks reduce risk when shipping changes to production.

When pipelines are managed as code and every release traces back to source revision, dependencies, build identity, and artifact digest, teams can release DSLs reproducibly, auditably, and with planned recovery. This is the foundation for a DSL to evolve from an internal tool into a software component with a stable release lifecycle.
