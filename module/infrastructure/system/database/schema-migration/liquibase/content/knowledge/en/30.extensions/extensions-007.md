# Evaluating Additional Features by Version and License

## 1. Evaluation Goal

Within the scope of **DATABASE_SCHEMA_MIGRATION_LIQUIBASE**, Liquibase helps manage schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history; teams must practice verifiable migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. When a requirement exceeds what the current toolset provides, teams may consider an extension, plugin, commercial edition, or upgrading to a version that includes the capability.

This decision has at least four independent dimensions:

1. **Capability:** does the feature genuinely solve the technical and operational problem?
2. **Compatibility:** does the feature work with the active Liquibase core, Java, Spring Boot, JDBC driver, and DBMS?
3. **Licensing:** does the organization hold legal rights to use that feature in the target environments, scale, and distribution model?
4. **Lifecycle:** can it be upgraded, tested, supported, replaced, and operated long-term?

An extension may satisfy technical requirements yet violate production licensing terms. Conversely, a feature included in a purchased tier might still be incompatible with your target Liquibase version or DBMS. Therefore, evaluate all four dimensions before adding a dependency to an artifact or pipeline.

After this lesson, you will be able to write feature requirements, distinguish extensions from core features and commercial tiers, verify version matrices, read license terms, run a proof of concept, quantify costs/risks, and document an auditable decision.

## 2. Distinguishing Types of Additional Features

### 2.1. Features Already Present in Liquibase Core

Before adding a dependency, inspect what your active Liquibase core version already provides. A requirement may already be covered by built-in change types, preconditions, contexts, labels, parameters, `modifySql`, formatted SQL changelogs, or existing commands.

If a feature exists in core but the project runs an older version, upgrading core may be simpler than adding an extension. Still, a core upgrade requires verifying checksums, SQL generators, APIs, Java runtime, and supported DBMS engines.

### 2.2. Extensions or Plugins

Extensions typically add one or more components:

- New change types modeling database operations.
- Additional parsers or changelog formats.
- SQL generators or database implementations.
- Preconditions, custom tasks, or commands.
- Integrations with storage services, deployment platforms, or external tools.

Extensions may be maintained by Liquibase, third-party vendors, or the community. Distribution source and naming alone do not guarantee support level. Verify the owner, repository, documentation, release cadence, issue reporting channel, and license scope.

### 2.3. Commercial Tiers or Editions with Dedicated Features

Some capabilities are distributed in commercial products/editions, support packages, or separately licensed services. Edition names, feature lists, licensing mechanisms, and terms can change over time. Never infer usage rights from artifact names, marketing pages, a single successful test run, or the ability to download a binary.

Verify against current product documentation and contracts:

- Which edition/tier includes the feature.
- Whether a license key, account, subscription, or entitlement is required.
- Whether licensing applies per developer, build agent, server, database, instance, or environment.
- Whether limits exist on database count, deployment targets, users, or nodes.
- Whether usage is permitted across CI, staging, production, disaster recovery, and air-gapped environments.

### 2.4. Drivers and Integrations That Are Not Liquibase Extensions

JDBC drivers, connection pools, Spring Boot starters, Maven/Gradle plugins, and CI tools extend pipeline capabilities without necessarily being Liquibase extensions. Each carries its own lifecycle, license, and compatibility matrix. Never lump everything under a generic "plugin" label and ignore individual dependency graphs or licenses.

| Category | Example Role | Must Verify |
|---|---|---|
| Liquibase core | Changelogs, changesets, checksums, SQL generation | Version, Java, DBMS, and behavioral changes |
| Extension | Additional change type or service | Core API, DBMS, publisher provenance, license |
| Commercial edition / tier | Entitlement-gated capability | Feature matrix, contract, deployment scope |
| JDBC driver | Database connectivity and metadata | Java, DBMS, TLS, authentication, license |
| Build / CI integration | Running `validate`/`update` in pipelines | Plugin version, runtime, secrets, and license |

## 3. Starting from Verifiable Requirements

Do not pick an extension just because a feature name sounds fitting. Describe the problem using a concrete scenario:

- **Actor:** who or which process needs the capability?
- **Trigger point:** is it used when authoring changelogs, building, reviewing, or deploying?
- **Inputs:** which changelogs, metadata, database connections, or configs are supplied?
- **Outputs:** which SQL, reports, artifacts, database states, or decisions are produced?
- **Failure behavior:** what happens on missing privileges, network loss, expired licenses, or unsupported DBMS engines?
- **Acceptance criteria:** what evidence proves the problem is solved?

For example, "we need pre-production migration checks" is too vague. Rewrite it as: "The pipeline must produce SQL previews for each supported DBMS, flag changesets containing destructive operations, archive review evidence per release, and halt when the target database is not allowlisted." Concrete specs allow comparing core, extensions, and commercial packages on equal footing.

### 3.1. Separating Mandatory vs. Desired Requirements

| Tier | Question | Evaluation Approach |
|---|---|---|
| Mandatory | Will releases or operations be blocked without this feature? | Pass/fail gate |
| Important | Does it significantly reduce errors, duration, or risk? | Evidence-based scoring |
| Optional | Is it convenient without changing core outcomes? | Consider only if low cost |
| Out of scope | Unrelated to the current use case? | Exclude from PoC |

Never turn a nice-to-have feature into a mandatory requirement without supporting data. Narrowing scope keeps PoCs focused and decisive.

## 4. Evaluating Features by Version

### 4.1. Identifying Exact Artifacts and Versions

For each candidate, record accurately:

- Artifact/package name and group/module.
- Exact version under evaluation.
- Publisher or official repository.
- Supported Liquibase core versions.
- Verified minimum/maximum Java versions.
- Supported DBMS engines, editions, and server versions.
- Supported Spring Boot versions or integration modes.
- Release date, maintenance status, and end-of-support date if published.

Never record simply "latest extension." Specific versions may be experimental, community, commercial, or end-of-life. Pin versions and checksum/artifact provenance in your build pipeline so every environment uses the exact same binary.

### 4.2. Compatibility Matrix Must Cover the Entire Stack

| Component | What to Verify |
|---|---|
| Liquibase core | APIs, parsers, SQL generators, checksums, and commands |
| Extension | Supported core versions, change types, and services |
| Java | Bytecode target, module system, TLS, and class loading |
| Spring Boot | Auto-configuration, dependency management, and bean lifecycle |
| JDBC driver | Metadata, authentication, transactions, and DBMS versions |
| DBMS | Engine, edition, version, compatibility mode, and SQL features |
| Build / CI | Maven/Gradle plugins, CLI, runtime image, and classpath |
| OS / container | Certificates, timezone data, filesystem, and CPU architecture |

An extension that runs in the Liquibase CLI may not run when packaged in Spring Boot. Likewise, a change type might parse cleanly while its SQL generator only supports certain DBMS engines. Mark each matrix cell distinctly as "vendor-supported," "verified internally," "unsupported," or "unverified."

### 4.3. Checking Changes Across Versions

Read release notes from your current version all the way to the target version—not just the final release's notes. Look for:

- New features, new limits, and changed defaults.
- Deprecated/removed APIs or attributes.
- Changelog syntax or configuration changes.
- Changes in checksums, snapshots, SQL generation, and transactions.
- Changes in licensing, editions, entitlements, or activation mechanisms.
- Known bugs and security advisories.
- Changes to minimum Java/DBMS versions or dependent extension versions.

Document impact on existing changelogs. A new feature might apply only to newly authored changesets; never assume it automatically modifies or upgrades existing changesets.

### 4.4. Distinguishing Published Compatibility from Tested Compatibility

These two statuses carry different weight:

- **Supported:** official documentation confirms the combination is within the support scope.
- **Verified internally:** the team executed test scenarios on that combination and archived evidence.

One successful test run does not replace vendor support guarantees. Conversely, appearing in a support matrix does not prove your organization's specific configuration is bug-free. Production should ideally have both forms of evidence, or explicitly log the risk when one is absent.

## 5. Evaluating Licenses and Usage Rights

### 5.1. Identifying Each Component's License

An application may bundle several license categories:

- Open-source licenses carrying differing rules for use, distribution, or source disclosure.
- Commercial licenses requiring subscriptions, entitlements, or license keys.
- Proprietary licenses for third-party vendor extensions.
- Terms governing JDBC drivers, build plugins, transitive libraries, or companion tools.

Never assume a dependency is free to use unconditionally just because its source is public or downloadable from a Maven repository. Never assume a dependency is approved for production just because a developer ran it locally.

For each artifact, record:

1. License name and license text version.
2. Official documentation URL or repository location.
3. Publisher and matching artifact/version.
4. Rights for use, modification, distribution, and deployment.
5. Notice, attribution, or source-availability obligations, if any.
6. Limits on users, servers, databases, environments, nodes, or deployments.
7. Subscription/support duration and post-expiration rights.
8. Audit, renewal, revocation, and license-key handling procedures.

### 5.2. Checking Deployment Scope

Read terms carefully to answer questions reflecting real usage:

- May developers run it on laptops and workstations?
- Do build agents, CI runners, and ephemeral containers count as separate installations/instances?
- Do staging, UAT, performance testing, and production share an entitlement?
- Are disaster recovery, standby, replicas, and failover environments covered?
- Are there caps on database, schema, user, node, or deployment target counts?
- Is it allowed in cloud, private cloud, on-premises, or network-isolated environments?
- May binaries be embedded in container images or redistributed to customers?

Never guess license counting from pod or database counts. Vendors define metrics differently; verify against the exact contract, order form, and license documentation for that product.

### 5.3. License Keys and Entitlements

If a feature requires a license key or token:

- Confirm the key covers the exact product, edition, and version.
- Determine when license verification occurs: at build time, command execution, or app startup.
- Test behavior when a key is expired, invalid, or cannot reach a license server.
- Determine whether outbound network, proxy, allowlists, or offline activation is needed.
- Store keys in a secret manager; never commit them into changelogs, properties, Docker images, or logs.
- Restrict secret read access and maintain rotation/revocation procedures.

A PoC running on a laptop with a developer license does not prove CI/CD or production holds valid entitlements. Test in the exact environment type and identity used at deployment.

### 5.4. Checking Transitive Dependency Licenses

Extensions may pull in many transitive libraries. An extension's license does not automatically cover its transitive dependencies. Use inventory/SBOM tooling and organizational license review workflows to:

- Enumerate direct and transitive dependencies.
- Flag unknown or policy-prohibited licenses.
- Retain required notices/attributions.
- Check obligations when distributing artifacts to customers.
- Monitor license changes across versions.

If distribution or commercial-use terms are unclear, escalate to legal/procurement before release. Technical evaluation never substitutes for legal sign-off.

## 6. Evaluation Workflow for an Additional Feature

### Step 1: Write Use Cases and Acceptance Criteria

Document the problem, users, execution flow, inputs/outputs, target DBMS engines, and failure conditions. Every criterion must be testable. Example: "The partition-creation change type must generate valid DDL for supported PostgreSQL versions, provide a documented rollback or forward-fix, and leave checksums of already-deployed changesets unchanged."

### Step 2: Check Core and Current Version

Check documentation for your current version to see if a built-in solution exists. If the capability lives in a newer core version, weigh core upgrade cost against adding an extension—including checksum, SQL generator, Java, Spring Boot, and DBMS risks.

### Step 3: Shortlist Candidates

For each candidate, record publisher, artifact, version, features, compatibility matrix, license, support channel, release cadence, and maintenance health. Never pull unverified-provenance binaries into production-like PoCs.

### Step 4: Verify Licensing Before Testing

Review terms covering developers, CI, staging, production, DR, and redistribution. If using a trial, document trial restrictions and never treat a trial as proof of long-term production rights.

### Step 5: Build a Small Proof of Concept

A PoC should include just one representative changelog or change type, one disposable database, and a minimal pipeline. Measure:

- Parsing/validation behavior.
- Generated SQL per DBMS.
- `update` behavior and history state.
- Rollback or forward-fix paths.
- Logs, errors, and execution duration.
- Behavior when licenses are missing or misconfigured.

The PoC must run on the exact planned core version, Java runtime, driver, and runtime image. IDE or laptop results are only partial evidence.

### Step 6: Test Compatibility and Operations

Test both empty databases and databases with history; test every DBMS in scope; test concurrency/locking, privileges, timeouts, secrets, networking, and CI/CD execution. If an extension supports only one engine, ensure clear plans exist for remaining engines.

### Step 7: Assess Cost and Risk

Calculate total cost of ownership: licenses/subscriptions, support, upgrade effort, testing, operations, training, security, dependency review, and replacement cost if the maintainer stops supporting it.

### Step 8: Record the Decision

Save outcomes as an Architecture Decision Record (ADR) or internal selection record. Document the choice, rationale, tested versions, verified licenses, limitations, accountable owner, and re-evaluation triggers.

## 7. Candidate Scoring Matrix

First apply mandatory pass/fail gates: valid license; compatible versions; no unaccepted vulnerabilities; meets minimum use-case requirements; operable in target environments. A candidate failing a mandatory gate must never be rescued by nice UI or extra bonus features.

Then score remaining criteria on a 1–5 scale:

| Criterion | Illustrative Weight | Evidence |
|---|---:|---|
| Functional fit | 25% | PoC meets business criteria |
| Version / DBMS compatibility | 20% | Compatibility matrix and test reports |
| Maintenance / support quality | 15% | Release cadence, issue handling, support |
| Operations and CI/CD integration | 15% | Trial pipeline, logging, secret handling |
| License and distributability | Mandatory gate | Verified license text / entitlement |
| Security and provenance | Mandatory gate | SBOM, publisher provenance, advisories |
| Total cost of ownership | 10% | Licensing, operations, upgrades, training |
| Replaceability | 15% | Export formats, plain SQL, exit options |

Weights are illustrative; teams should adjust them to match each use case's priorities. Never total scores if licensing or security failed mandatory gates. Record rationale for each score rather than producing an unexplained aggregate number.

### 7.1. Hypothetical Comparison Example

Suppose a team needs an SQL preview report classifying risky migrations:

| Option | Pros | Limitations to Check |
|---|---|---|
| Existing core + CI scripts | Minimal dependencies, full team control | Team must maintain parsing and reporting logic |
| Community extension | Fast adoption, source readable | Support, compatibility, licensing, and maintenance depend on project |
| Commercial package | Potential support/SLA and integrated workflows | Entitlements, cost, deployment scope, and vendor lock-in |
| Custom internal extension | Full control over behavior and integration | Development, testing, API compatibility, and maintenance burden |

There is no default winner. If existing scripts meet all criteria, adding an extension increases dependency surface without commensurate value. If audit/support requirements are mandatory and a commercial package satisfies them under valid licensing, the cost may be justified.

## 8. Testing Features by Version and DBMS

### 8.1. Test Matrix

| Scenario | Liquibase Core | DBMS | Evidence to Archive |
|---|---|---|---|
| Parse/validate changelog | Target version | Offline or as required by extension | Parser accepts valid config |
| Generate SQL | Target version | Each supported engine | SQL preview and diffs |
| Fresh install | Target version | Empty database | Objects, data, and history |
| Upgrade path | Target version | Database with history | Pending changesets and checksums |
| Rollback/forward-fix | Target version | Test database | Post-recovery state |
| Permissions | Target version | Migration/runtime principals | Required grants and denied actions |
| Licensing | Target version/edition | CI/staging/production-like | Valid entitlement |
| Packaging | Real artifact | Real runtime image | Extension/resources loaded |

If the product supports PostgreSQL, MySQL, SQL Server, and Oracle, each engine requires dedicated tests. Never use H2 as substitute evidence for production DBMS SQL generators, metadata, or DDL.

### 8.2. Testing from Both Database States

An **empty database** tests greenfield installation paths. A **database with existing history** tests how the new extension/version handles `DATABASECHANGELOG`, checksums, preconditions, and pending changesets. Both are essential.

Databases with history should be built from sanitized copies or representative synthetic datasets. Preserve metadata structures and edge-case states needed to reproduce real scenarios.

### 8.3. Testing Failure Behaviors

Test scenarios such as:

- Extension absent from classpath.
- Core version unsupported by extension.
- Missing, expired, or invalid license key.
- CI unable to reach license server in isolated networks.
- DBMS does not support the change type or syntax.
- Migration user lacks DDL/metadata privileges.
- Two runners request the lock concurrently.
- Connection timeout after DDL may already have executed.

Record identifiable errors, log messages, exit codes, database state, and recovery steps. Good features fail diagnosably and never mask half-completed states.

## 9. Controlling Dependencies and Provenance

### 9.1. Pinning Artifacts and Verifying Sources

Pin extension versions and direct dependencies; avoid floating tags or downloading binaries from uncontrolled URLs. Prefer official repositories or vetted internal registries. Archive checksums/signatures or provenance per organizational supply-chain policy.

Inspect the dependency graph to detect:

- Extensions pulling in a different `liquibase-core` version.
- Two extensions demanding incompatible APIs.
- Unexpected JDBC driver overrides.
- Conflicting logging, parser, or YAML libraries.
- Dependencies carrying unaddressed licenses or security advisories.

### 9.2. SBOM and Security Checks

Generate a Software Bill of Materials (SBOM) for artifacts containing extensions. Record names, versions, sources, licenses, and transitive dependencies. Scan vulnerabilities per organizational policy, covering both extensions and bundled libraries.

Even a small extension runs with the elevated database privileges of the migration job. Source/provenance review, least privilege, network egress controls, and secret scoping are therefore critical. Never grant broad production privileges to an unvetted plugin.

### 9.3. Separating Build-Time vs. Runtime Extensions

Some plugins are needed only at build/CLI time; others must be on the classpath when the application runs Liquibase. Misplacing a dependency scope can let builds pass while runtime throws class-not-found errors, or bloat production images with unneeded libraries.

Document exactly which phase loads the extension: authoring, `validate`, SQL generation, migration job, or Spring Boot startup. Separate dependency scopes accordingly and test the final artifact.

## 10. Deploying Licenses Safely

When a license key/token is required, supply it only to processes that need the feature:

- Use a secret manager or CI/CD secret injection mechanism.
- Never place keys in changelogs, source code, container image layers, or Git-committed properties files.
- Avoid passing secrets on command lines where process lists or shell history may expose them.
- Never print secret values in debug logs.
- Scope secret read access by environment and service account.
- Maintain key revocation/rotation workflows for personnel or runner changes.
- Document network requirements for license servers, proxies, DNS, and system clocks.

For air-gapped environments, verify offline activation/renewal procedures in official documentation before selecting a solution. Never wait until production to discover a license requires outbound internet access.

An expired license or unreachable validation server may disable features, fail commands, or fall back to restricted mode; exact behavior varies by product. Test those scenarios directly and write runbooks. Never assume license checks only happen at build time if the feature enforces licensing at runtime.

## 11. Integrating into Spring Boot and CI/CD

### 11.1. Separating Configuration by Environment

If the extension runs in a dedicated migration job, ensure the job carries the exact extension classpath and license entitlement. The application runtime does not need to package the extension if it does not run Liquibase at startup. If Spring Boot runs Liquibase itself, the extension must exist on the runtime classpath and licensing/configuration must be supplied to that process.

Cross-check:

- Spring Boot version and actual loaded Liquibase core.
- Extension version and dependency graph.
- JDBC driver used by the migration datasource.
- Changelogs, contexts, labels, parameters, and schemas.
- License keys/entitlements across CI, staging, and production.

### 11.2. Reference Pipeline

~~~text
Resolve pinned dependencies
        |
        v
Generate SBOM and license report
        |
        v
Validate changelog with target extension
        |
        v
Generate SQL for each supported DBMS
        |
        v
Run PoC/integration tests on fresh and upgraded databases
        |
        v
Review license, security and compatibility evidence
        |
        v
Approve artifact and target environment
        |
        v
Run migration with scoped credentials/entitlement
        |
        v
Verify DATABASECHANGELOG, schema and application
~~~

The pipeline should fail fast on missing artifacts, wrong versions, invalid licenses, or unsupported DBMS engines. Archive SQL previews, test reports, SBOMs, and license decisions tied to the exact released commit/artifact.

### 11.3. Prevent Divergence Between CLI and Application

If CI uses the Liquibase CLI while Spring Boot uses the library, align core/extension versions or document why they differ. The same changelog can behave differently across differing classpaths. Test both CLI and application runtime paths whenever production may invoke both.

## 12. Managing Lifecycle and Dependency Risk

### 12.1. Release Cadence and Support

Evaluate release frequency, issue response times, repository activity, maintainer count, security-fix policies, and support timelines. Community extensions can work well, provided the team accepts maintenance responsibility if upstream activity stops.

### 12.2. Lock-In and Replaceability

An extension may introduce custom change types or proprietary changelog formats. Before adopting, ask:

- Can Liquibase core still read changelogs if the extension is removed?
- Can changes migrate to plain SQL or standard core change types?
- Can generated SQL be archived and reviewed independently?
- Can a license or service terminate without losing the ability to read history?
- Could the team maintain an internal fork if the vendor ceases releases?

Not all lock-in is bad; high-value capabilities can justify dependency trade-offs. What matters is recognizing exit costs and preparing a fallback if that dependency becomes unavailable.

### 12.3. Upgrading and Retiring Extensions

When upgrading an extension:

1. Read release notes and compatibility matrices.
2. Check dependency graphs, licenses, and advisories.
3. Run `validate` and SQL previews.
4. Test both fresh installs and upgrades from databases with history.
5. Verify checksums, metadata, rollbacks, and failure behavior.
6. Roll out progressively across environments with monitoring and stop points.

When retiring an extension, do not remove the dependency before checking whether older changelogs still require its parser/change type for `validate` or rollback. You may need to retain it in historical validation pipelines, translate changes via new SQL/core changesets, or maintain a dedicated history tool. Never edit already-deployed changesets solely to drop a dependency.

## 13. Decision Example: Should You Buy or Add an Extension?

A team needs a specialized change type to create objects that current Liquibase core does not express directly. Three options exist:

**Option A — Native SQL in changesets:** fits when syntax is stable, DBMS scope is narrow, and the team can test SQL/rollback thoroughly. Zero extra license cost, but the team owns dialect handling and maintenance.

**Option B — Community extension:** fits when maintainers are active, releases support your core version, target DBMS engines are covered, and the license permits deployment. Plan for potential forking or self-maintenance.

**Option C — Commercial extension/package:** fits when features, support, or SLAs deliver high value and entitlements cover developers, CI, staging, production, and DR. Account for subscriptions, renewals, license servers, deployment caps, and exit costs.

The final choice is not based on feature count alone. Pick the option satisfying mandatory requirements with verified compatibility, valid usage rights, and acceptable lifecycle cost.

## 14. Evaluation Record Template

You can use the following structure for each candidate:

| Field | What to Record |
|---|---|
| Use case | Problem statement and users |
| Capability | Specific behavior required |
| Candidate | Core version, extension/artifact, or edition |
| Version | Exact version and evaluation date |
| Compatibility | Java, Liquibase core, Spring Boot, drivers, DBMS |
| License | License name, entitlements, environments, limits |
| Security | Provenance, SBOM, advisories, secrets/networking |
| PoC | Changelogs, databases, and scenarios executed |
| Results | Pass/fail per criterion |
| Operations | Logging, support, upgrades, rollbacks, air-gap |
| Cost | Licensing, engineering, maintenance, support |
| Exit plan | How to replace or discontinue use |
| Decision | Adopt / Reject / Defer and approver |
| Re-review | Timeframe or event triggering re-evaluation |

Attach license texts, release notes, test reports, SQL previews, and SBOMs to this record. Where an item remains unverified, name the owner and gate condition required before production.

## 15. Common Evaluation Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Choosing an extension by feature name | May fail real use-case requirements | Write acceptance criteria before PoC |
| Checking only Liquibase version | Misses Java, Spring Boot, JDBC, and DBMS gaps | Use a full-stack matrix |
| Assuming downloadable means licensed | License violation or missing entitlement | Read current license and contracts |
| Running PoC only on developer laptop | CI/production may lack keys, network, or classpath | Test in exact runtime image and environment |
| Testing only empty databases | Misses checksum and upgrade-path failures | Test databases with existing history |
| Relying only on marketing matrices | Misses DBMS/version limits and usage terms | Cross-check technical docs and license text |
| Ignoring transitive dependencies | Misses licenses, CVEs, and conflicts | Run dependency tree, SBOM, and security scans |
| Baking license keys into images/logs | Hard to rotate and prone to leakage | Use secret manager with least privilege |
| Having no extension exit plan | Old changelogs become unreadable/un-rollbackable | Define exit strategy before adoption |
| Using trials as production proof | Trials may differ in features or scope | Verify production entitlements separately |

## 16. Pre-Approval Checklist for Additional Features

- [ ] Use cases and acceptance criteria are concretely defined.
- [ ] Confirmed current or target Liquibase core alone does not suffice.
- [ ] Recorded exact artifact, publisher, and version.
- [ ] Verified compatibility matrix across Java, Liquibase core, Spring Boot, JDBC, and every DBMS.
- [ ] Read release notes, breaking changes, deprecations, and security advisories.
- [ ] Distinguished core features, extensions, integration plugins, and commercial editions.
- [ ] Verified licenses of direct and transitive dependencies.
- [ ] Entitlements cover developers, CI, staging, production, DR, and real distribution paths.
- [ ] License keys/activation tested in target environments, including air-gapped if needed.
- [ ] Dependencies pinned, artifact provenance and SBOM archived.
- [ ] PoC executed on intended runtime image, classpath, and JDBC driver.
- [ ] Tested `validate`, SQL preview, fresh install, upgrade from history, and rollback/forward-fix.
- [ ] Tested failure modes: missing extension, insufficient privileges, invalid license, unsupported DBMS.
- [ ] Support owner, upgrade cadence, and unmaintained-extension plan exist.
- [ ] Exit plan preserves changelog readability and history management.
- [ ] Decision and evidence stored in ADR/records with a scheduled re-review.

**Conclusion:** evaluating additional features for **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** requires examining functional value, version compatibility, license rights, and long-term operability together. Start from measurable use-case criteria; verify Liquibase core, extensions, Java, Spring Boot, JDBC, and DBMS; read license terms for your exact environments; test both empty databases and databases with history; and check dependencies, security, secrets, and exit plans. Approve adoption only with technical evidence, valid entitlements, and a clear maintenance owner.
