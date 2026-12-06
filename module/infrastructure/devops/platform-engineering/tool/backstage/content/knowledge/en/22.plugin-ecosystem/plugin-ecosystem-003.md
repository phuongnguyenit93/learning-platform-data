# Evaluating Maintenance Quality, Dependencies, and Permission Scope

## Learning Objectives

After this lesson, you will be able to:

1. Identify the frontend, backend, common, and module packages that make up a Backstage plugin.
2. Evaluate maintenance via maintainers, releases, changelogs, issues, pull requests, CI, and documentation.
3. Verify compatibility with the Backstage release, frontend/backend systems, and runtime.
4. Analyze direct dependencies, transitive dependencies, vulnerabilities, and the supply chain.
5. Build a permission matrix covering a plugin's data, APIs, credentials, and actions.
6. Distinguish Backstage permissions from OAuth scopes and service account permissions at the target system.
7. Assess trust boundaries, operational costs, upgradability, and rollback capabilities.
8. Use an evidence-backed scorecard to decide whether to pilot, deploy, or reject a plugin.

> **DEVOPS_BACKSTAGE Context:** A developer portal combines the Software Catalog, ownership metadata, Software Templates, and TechDocs into a self-service experience while integrating DevOps tools, identity management, and secure deployment. Plugins connect the portal to CI/CD, cloud, Kubernetes, security, and internal systems. Every plugin also expands the dependency graph, attack surface, and operational responsibility. The Platform Engineering team must evaluate these factors before installation.

## 1. Understanding the Exact Plugin Type Under Evaluation

A single Backstage capability may span multiple packages. Before evaluating, identify the exact components that will be installed.

| Package type | Role | Questions to ask |
| --- | --- | --- |
| Frontend plugin | Pages, tabs, cards, entity content, or UI extensions | Is it compatible with the app's frontend system and UI dependencies? |
| Backend plugin | APIs, data processing, schedulers, and system integrations | What permissions does the plugin run with, and what databases or credentials does it need? |
| Common package | Shared data types, API contracts, or utilities | Is the public API stable and compatible with both frontend and backend? |
| Node library | Clients or logic used in the backend | Does it have runtime, network, or credential dependencies? |
| Backend module | Extends a backend plugin via an extension point | Does the module match the target plugin version? |
| Permission module | Registers permission policies or authorization integrations | Are permissions enforced on the backend? |

A CI/CD integration plugin might include a frontend to display pipelines, a backend to call the CI provider, and a common package to share data types. If you only inspect the frontend, you may overlook repository access or tokens used by the backend.

With the new backend system, plugins provide functionality, modules extend plugins via extension points, and core services provide logging, configuration, database, and HTTP. Plugins can be deployed as separate backend deployments. See [Backend System](https://backstage.io/docs/backend-system/) and [Backend Plugins](https://backstage.io/docs/backend-system/architecture/plugins/).

## 2. The Plugin Directory Is for Discovery

The Backstage Plugin Directory helps discover plugins by category and capability. It distinguishes core features from community- or vendor-developed plugins. The directory page also notes that listed plugins have not been thoroughly vetted by the Backstage core team; organizations must perform their own due diligence before installing.

Do not decide based solely on:

- Whether the plugin appears in the directory.
- Number of GitHub stars or package downloads.
- Developer name or package namespace.
- A polished UI screenshot.
- A demo running successfully on a different Backstage version.

These signals are useful for gauging popularity, but they do not prove a plugin is secure, actively maintained, or compatible with your Backstage instance.

When opening a plugin in the directory, identify:

1. Exact plugin and package names.
2. Publishing developer or organization.
3. Source repository and license.
4. Whether the plugin includes frontend, backend, or both.
5. External systems the plugin connects to.
6. Supported Backstage and runtime versions.
7. Installation, configuration, permission, and upgrade documentation.

If the directory lacks sufficient details, open the source repository and metadata for the exact package. Do not infer a package name solely from a display name. [Plugin Directory](https://backstage.io/plugins/).

## 3. Evaluating Maintenance Quality

Maintenance quality reflects the likelihood that a plugin will receive bug fixes, dependency updates, and adaptations to Backstage changes over its lifetime.

### 3.1. Maintainers and Ownership

Check:

- Is there a clear maintainer or accountable organization?
- Does the repository have a README, bug reporting process, and support channel?
- Can more than one person review and publish releases?
- Do maintainers respond to issues or pull requests?
- Is there a vulnerability intake process?
- Is there commercial support or an SLA if the plugin is business-critical?

A repository with a single maintainer is not automatically bad, but it introduces bus factor risk. If that individual stops maintaining it, the organization may have to fork and assume ownership.

### 3.2. Development Activity

Do not look only at the latest commit date. Inspect the full development history:

| Signal | What to observe |
| --- | --- |
| Releases | Are releases published on a reasonably clear cadence? |
| Changelog | Are bug fixes, breaking changes, and upgrade paths documented? |
| Issues | Are critical issues acknowledged and resolved? |
| Pull requests | Is there review, CI, and feedback for contributors? |
| CI | Do build, lint, and tests run automatically? |
| Tests | Are critical logic, APIs, and permissions covered by tests? |
| Documentation | Are installation, configuration, limitations, and migrations documented? |
| Security | Is there a SECURITY.md, reporting process, and advisory handling? |

Old commits can be a warning sign, but they are not enough to declare a plugin dead. A stable plugin may require few changes. Combine release history, open issue backlog, CI status, compatibility, and maintainer responsiveness.

Conversely, frequent commits do not prove quality: changes might be untested, lack a changelog, or break APIs without upgrade guidance.

### 3.3. Long-Term Support

Ask:

- Does the plugin clearly state which Backstage releases or package versions it supports?
- Does it track changes in the frontend system and backend system?
- When Backstage ships a new release, do maintainers update compatibility?
- Is there a deprecation and migration process?
- Does the plugin rely on internal APIs or alpha exports?
- If maintainers become inactive, is the organization capable of forking and maintaining it?

For portal-critical plugins, designate an internal owner, an upgrade reviewer, and a contingency plan if upstream stops responding.

## 4. Checking Compatibility with Your Backstage Instance

Compatibility is more than installing a package successfully. The plugin must work with the exact release, frontend/backend architecture, Node.js, TypeScript, and packages used by your application.

### 4.1. Backstage Releases and Package Versions

Backstage has a main release line and a preview release line. Main releases ship on a monthly schedule; preview releases ship more frequently with fewer guarantees around breaking changes.

A Backstage release is a set of packages verified to work together. Backstage release numbers do not follow SemVer in the conventional way; individual package versions have their own policy.

When evaluating a plugin, check:

- Which Backstage releases does the plugin declare support for?
- Are the frontend and backend packages compatible with the same release?
- Do `peerDependencies` accept your app's versions?
- Are specific versions of Node.js, React, TypeScript, or Yarn required?
- Does it depend on core packages from a newer release than your current app?
- Does the plugin use alpha or beta exports?

### 4.2. Version Skew Between Frontend and Backend

If a plugin has both frontend and backend packages, verify their versions against the release policy. Backstage requires corresponding frontend and backend plugins to belong to the same release; the backend must be deployed before or at the same time as the frontend.

Key principles:

- The App Core group must share the same Backstage release.
- App Core must be at the same or a newer release than Plugin Core and the plugin's transitive dependencies.
- Plugin Core and Library packages of the same plugin must align with the same release.
- Matching frontend/backend packages must be upgraded together.

This is why you should not grab the latest individual package from npm without verifying its corresponding release.

### 4.3. API Release Stages

Backstage categorizes exports into stages:

| Stage | Meaning | Compatibility risk |
| --- | --- | --- |
| `@public` | Stable API, present at the main entry point | Better suited for long-term integration |
| `@beta` | API being finalized, imported from a separate entry point | May change between releases |
| `@alpha` | Experimental API with no stability guarantee | Must accept potential major changes |

If a plugin relies on alpha exports, document this explicitly in the decision record. Successful TypeScript compilation does not prove an API is stable.

### 4.4. Frontend System and Backend System

Older plugins may use legacy frontend APIs like `createPlugin` or `createRoutableExtension`. Newer plugins may be built on the New Frontend System. Backend plugins may likewise use the legacy backend system or `createBackendPlugin` from the new system.

Before selecting a plugin, determine:

- Which frontend system does the plugin use?
- Which backend system does the plugin backend use?
- Is a migration adapter needed?
- Is there documentation for the architecture you are running?
- Is there a new module to extend an existing plugin?

If your organization uses the new systems, prefer packages maintained for those systems. If you must use a legacy plugin, document conversion costs and support limitations.

## 5. Analyzing Dependencies and the Supply Chain

A plugin can pull in many packages beyond its direct dependencies. A small package might introduce HTTP libraries, cloud SDKs, parsers, or a large dependency chain.

### 5.1. Inspecting the Dependency Graph

Inspect each package's `package.json`:

- `dependencies`: packages required at runtime.
- `peerDependencies`: packages the app must provide at compatible versions.
- `devDependencies`: package build/test tools.
- `optionalDependencies`: optional dependencies that may affect specific environments.
- `engines`: runtime requirements such as Node.js.
- `scripts`: commands executed on install, build, or publish.

In a Yarn-based Backstage monorepo, trace dependencies using:

```bash
yarn why @vendor/plugin-deployments
yarn why @vendor/deployments-client
```

Replace illustrative packages with actual packages. Check both direct and transitive dependencies; flag packages with access to the filesystem, network, cloud SDKs, or credentials.

### 5.2. Checking Vulnerabilities and Patches

Check:

- Vulnerabilities in direct packages.
- Vulnerabilities in transitive dependencies.
- Whether patched versions exist.
- Whether patches fall within the version range required by the plugin.
- Whether any dependency is unmaintained or no longer published.
- Whether packages can be updated without forking the plugin.

Use audit tools aligned with your package manager and security policy. Interpret findings based on impact and exploitability in actual code paths; raw alert counts alone do not reflect true risk.

Backstage emphasizes the operator's responsibility to maintain resolved dependencies in the lockfile and apply security patches. Tools like Dependabot, Snyk, or Renovate can help detect and propose updates.

### 5.3. Verifying Package Provenance

Before installing a package, verify:

- From which repository is the package published?
- Do the publisher name and organization match the official source?
- Does the published version have a corresponding git tag/release?
- Do artifacts have provenance or a verifiable release pipeline?
- Are there typosquatting packages resembling official packages?
- Are there unusual install scripts or binary downloads from unknown sources?
- Does the license allow organizational use and distribution?

Do not assume a package with the `@backstage` prefix or a Plugin Directory listing is automatically safe. Verify the actual publisher and repository.

### 5.4. Lockfiles and Reproducibility

After installing a plugin:

- Review changes in `package.json` and `yarn.lock`.
- Confirm versions resolved properly.
- Run immutable installs in CI.
- Check for duplicated package versions if they cause conflicts or bloat bundle sizes.
- Record the plugin version, Backstage release, and runtime in the decision record.

You can use this command to bump Backstage package versions during platform upgrades:

```bash
yarn backstage-cli versions:bump
```

This command updates Backstage packages along a release line. For third-party plugins, you still need to read their release notes and compatibility info; do not treat the bump command as confirmation that all plugins are compatible.

## 6. Evaluating Plugin Permission Scope

Permissions are among the most critical criteria. Start by asking: what does the plugin need to do, on which resources, on whose behalf, and with which credentials?

### 6.1. Distinguishing Permission Layers

| Permission layer | Scope | Example |
| --- | --- | --- |
| Backstage permission | Which actions a user is allowed to perform in the plugin | Read deployments, trigger pipeline |
| Resource permission | Permissions tied to a specific resource | View deployments only for services you own |
| OAuth/API scope | Which APIs a token can call on the target system | Read repository, trigger workflow |
| Service account/IAM | What the backend can do in the cloud or CI | Read cluster status, create deployment |
| Database permission | Which data the plugin can read/write | Plugin-specific tables, shared schema |
| Network permission | Which endpoints the plugin can call | Git provider, cloud API, internal gateway |

These layers do not substitute for one another. Backstage permissions might allow a user to open a page, yet the token the backend uses to call a cloud API could still hold broader privileges than the actions the user is permitted to perform.

### 6.2. Is the Permission Framework Integrated?

Plugins supporting the permission framework typically declare the permissions they provide and require the backend to check authorization decisions before executing actions.

Check:

- Does the plugin declare permissions for critical read/write operations?
- Does it distinguish Basic permissions from Resource permissions?
- Do resource types carry enough metadata for policies to evaluate?
- Does the backend enforce permissions before returning data or executing side effects?
- Does the frontend use permissions to show/hide corresponding actions?
- Are there tests for ALLOW, DENY, and CONDITIONAL decisions?

Frontend gating helps the UI reflect permissions, but the backend must be the enforcement point for authorization. Direct calls to unauthorized endpoints must still be rejected.

### 6.3. Required Permissions Matrix

Example evaluation for a deployment plugin:

| Action | Required permission | Minimum scope |
| --- | --- | --- |
| View deployment status | `deployment.read` | Managed projects/namespaces only |
| View logs | `deployment.logs.read` | Services within user's scope only |
| Trigger deployment | `deployment.run` | Authorized environments only |
| Update configuration | `deployment.config.update` | Delegated configurations only |
| Read secrets | `deployment.secret.read` | Only when strictly required by use case; avoid displaying raw secrets |

The permission names in this table are illustrative examples for building a matrix, not built-in Backstage permissions.

A plugin that only displays pipeline status should not require repository admin rights or cloud write access. If a plugin demands broader permissions than the use case warrants, ask maintainers for clarification or design a separate, narrower credential/service account.

### 6.4. Credentials and Delegated Access

Verify:

- Where are tokens stored and who can read them?
- Does the token belong to a user or a service account?
- Does the plugin support delegated access?
- Are credentials logged or placed in URLs?
- Do tokens have expiration, rotation, and revocation mechanisms?
- Can separate credentials be used per environment or tenant?
- Does the plugin send tokens to any endpoint other than the intended provider?

Never pass secrets through frontend config or bundles. Do not grant a single shared admin token for all operations if the plugin only needs to read data.

### 6.5. When a Plugin Does Not Support the Permission Framework

If a plugin does not integrate with the permission framework, document that gap clearly in the evaluation. You may still deploy it behind a reverse proxy, backend wrapper, or external control layer, provided every route and action is verified.

Never treat hiding tabs, buttons, or routes on the frontend as permissions. If a backend endpoint does not verify identity/permissions, users can invoke the endpoint directly.

## 7. Evaluating Trust Boundaries and Attack Surface

The Backstage Threat Model treats external plugins as third-party code requiring vetting. Plugins running on the host can access configuration and secrets provisioned to the backend. Backstage does not automatically sandbox plugins to isolate malicious code.

### 7.1. Configuration and Secrets

Check what the plugin does:

- Which keys in `app-config.yaml` does it read?
- Does it require Git provider, CI, cloud, or monitoring tokens?
- Does it log request headers or responses containing secrets?
- Does it write credentials to a database, cache, or file?
- Does it support secret rotation?
- Does it restrict which hosts the backend is allowed to call?

Misconfiguration or allowing a URL reader to hit sensitive endpoints can introduce SSRF risks or expose metadata services. Only allow the backend to read necessary hosts and validate any URLs the plugin accepts from users.

### 7.2. Backend Isolation

The backend system models plugins as independent units and allows communication over the network. However, deploying plugins on the same host or sharing a database/cache does not inherently create a strong security boundary.

If a plugin handles sensitive data or requires broad cloud permissions:

- Consider deploying the plugin in a separate backend.
- Use a dedicated database and credentials where true trust boundaries are needed.
- Restrict network egress and allowed endpoints.
- Grant access only to required resources.
- Monitor logs, metrics, and actions with side effects.

### 7.3. Frontend Bundle

Never put secrets in a frontend plugin. Frontend code is shipped to the browser and can be downloaded, inspected, or read from minified bundles by users.

Hiding a component or route does not make frontend code secret. All sensitive data and privileged actions must be protected on the backend or target system.

### 7.4. Data and Target System Access

A plugin might read the Catalog, call Git, query Kubernetes, or send commands to CI/CD. List:

- API endpoints called.
- HTTP methods and types of data sent.
- Service accounts or user tokens used.
- Accessible namespaces, projects, repositories, and environments.
- Read-only operations vs. state-changing operations.
- How permissions are audited and revoked.

For operations with side effects such as deploying, deleting, rotating secrets, or creating resources, require explicit permissions, scope validation, and audit logs.

## 8. Evaluating Operability

A good plugin must be deployable, observable, upgradable, and recoverable in a real environment.

| Area | Check questions |
| --- | --- |
| Configuration | Are schema, defaults, and validation clearly defined? |
| Database | Are migrations, backups, and rollback guides provided? |
| Scheduler | Are intervals, retries, and concurrency limits configurable? |
| Scalability | Does it store in-memory state that breaks across multiple replicas? |
| Network | Are timeouts, retry/backoff, and rate limits implemented? |
| Observability | Are logs, metrics, health checks, and correlation IDs available? |
| Failure handling | How does the plugin respond when a provider loses connectivity? |
| Data retention | How long are cached/logged/historical records retained? |
| Recovery | Can it recover after a failed deployment or failed migration? |
| Support | Who receives alerts and handles incidents? |

Backstage recommends that backend plugins be horizontally scalable. Plugins should not rely solely on in-memory state; if state is needed, store it in an external service or ensure replicas coordinate properly.

### 8.1. Hidden Operational Costs

Assess total cost including:

- Configuration and integration time.
- Upgrade effort when Backstage changes.
- Effort to monitor dependencies and security advisories.
- Cloud/API call costs or licensing fees.
- Effort to handle upstream errors from external systems.
- Database, storage, and backup needs.
- Training developers and operations teams.
- Risk of relying on a single maintainer or vendor.

A free plugin can still incur high operational costs if it requires frequent forking or self-maintaining a large dependency graph.

## 9. Plugin Evaluation Scorecard

Use a 0–5 scale for each criterion:

- 0: No evidence or does not meet requirements.
- 1: Severe risk, major changes needed.
- 2: Partially meets requirements, significant gaps.
- 3: Acceptable fit, mitigations available.
- 4: Good, clear supporting evidence.
- 5: Very good, tested and backed by a reliable maintenance process.

Weighting table:

| Criterion group | Weight | Assessment focus |
| --- | ---: | --- |
| Functional fit | 10 | Meets use case without creating redundant features |
| Maintenance | 20 | Maintainers, releases, issues, CI, changelog, security response |
| Compatibility | 15 | Backstage release, frontend/backend, Node, TypeScript, API stage |
| Dependencies & supply chain | 15 | Dependency graph, CVEs, provenance, license, lockfile |
| Permission & security | 25 | Permission integration, least privilege, secrets, trust boundary |
| Operations | 15 | Scalability, observability, migrations, recovery, support |
| **Total** | **100** | |

Calculating total score:

```text
Total score = Σ (group score / 5 × group weight)
```

For example, if a plugin scores 4/5 on Maintenance with weight 20, its contribution is 4 / 5 × 20 = 16.

Reference thresholds:

| Score | Recommendation |
| ---: | --- |
| 80–100 | Suitable for pilot after addressing remaining risks |
| 65–79 | Conditional deployment only, with an owner and mitigation plan |
| Below 65 | Not ready for production portal |

Scores do not override hard gates. Regardless of total score, a plugin must be blocked if it has unresolved critical vulnerabilities, unverified package origin, demands privileges far exceeding the use case, or fails to protect sensitive data.

If evidence for a criterion is missing, record Unknown and require further verification. Never assign a high score just because no issues were spotted yet.

## 10. Pre-Installation Vetting Process

### Step 1: Define the Use Case

Clearly document the problem the plugin solves, user groups, data to display, and permitted actions. Compare against core plugins or existing features to avoid installing duplicate solutions.

### Step 2: Identify Packages and Maintainers

From the Plugin Directory, locate the repository, package names, publisher, license, and plugin type. Check both frontend and backend packages if applicable.

### Step 3: Check Maintenance and Compatibility

Read releases, changelogs, issues, pull requests, CI, and compatibility docs. Cross-check against the portal's current Backstage release, runtime, and frontend/backend systems.

### Step 4: Analyze Dependencies

Read package metadata, peer dependencies, install scripts, runtime requirements, and transitive dependencies. Run organizational dependency/security audit tools, review the lockfile, and note any unresolved CVEs.

### Step 5: Build a Permission Matrix

List APIs, resources, actions, OAuth scopes, service accounts, secrets, and network endpoints. Check whether the plugin integrates with the Permission Framework and where the backend enforces checks.

### Step 6: Test in an Isolated Environment

Install the plugin into a Backstage test instance matching production's release and runtime. Use test credentials with minimum scope. Check routes, APIs, logs, network calls, database migrations, and permissions.

### Step 7: Review and Approve

Compile the scorecard, hard gates, residual risks, accountable owner, and rollback approach. Plugins with cloud, deployment, secret, or sensitive data permissions require review by the security team and target system owners.

### Step 8: Controlled Rollout

Start with staging or a small user group. Monitor errors, latency, rate limits, permission denials, and API usage. Expand only after evidence confirms proper operation.

### Step 9: Periodic Review

Track new releases, security advisories, dependency alerts, provider API changes, and maintainer status. Set a review cadence based on the risk level and privileges held by the plugin.

## 11. Decision Example: A Deployment Visualization Plugin

Suppose the Platform Engineering team wants to install an illustrative plugin `@vendor/plugin-deployments` so developers can view status and trigger deployments.

Initial assessment:

| Criterion | Required evidence | Decision question |
| --- | --- | --- |
| Functional fit | Demo with the org's deployment service | Does it display the right entities and environments? |
| Maintenance | Releases, changelog, CI, maintainers | Is someone accountable when Backstage upgrades? |
| Compatibility | Frontend/backend versions, peer dependencies | Is it compatible with the current release? |
| Dependencies | Cloud/CI SDKs, package audit, license | Are there risky dependencies or unusual install scripts? |
| Permission | Read/run/update permissions, resource scope | Does it distinguish viewing status from triggering deploys? |
| Credentials | OAuth scopes or service account | Does the token require system-wide admin rights? |
| Operations | Retries, timeouts, rate limits, logs | Could provider failures degrade the entire portal? |
| Recovery | Rollback, config migration | Can the plugin be turned off without losing critical data? |

Proposed permission matrix:

- Developers view deployment status for services they have access to.
- Developers trigger deployments to development environments if policy allows.
- Production deployments require separate permissions and potentially an approval workflow.
- The plugin does not display raw secrets.
- The backend uses credentials scoped to specific projects/namespaces.

If the plugin relies on a single shared admin token with no mechanism to restrict production actions, require the vendor to add controls or implement a separate integration backend layer before piloting.

## 12. Red Flags and How to Handle Them

| Red flag | Risk | Action |
| --- | --- | --- |
| Repository/publisher cannot be identified | Spoofed or unknown-origin package | Halt installation and verify release source |
| No releases/changelog or unresponsive maintainer | No bug-fix path | Require support commitment or prepare to fork |
| Peer dependencies do not support Backstage release | Build or runtime failures | Do not force install; find compatible version |
| Heavy use of alpha APIs without migration path | High upgrade cost | Test separately and set usage timebox |
| Dependency has unresolved critical CVE | Compromise risk | Block deployment until an approved mitigation exists |
| Demands admin token for read-only functionality | Over-privileged access | Reduce scope or reject |
| UI hides actions but backend lacks permission checks | Direct API invocation possible | Require backend authorization |
| Logs contain tokens or secrets | Credential leak | Do not deploy until fixed |
| Plugin keeps state in memory across multiple replicas | Divergent data or lost state | Require externalized state or controlled deployment limits |
| No database migrations/rollback | Hard to recover on upgrade | Test migrations in staging and require rollback plan |
| No proper timeouts or retries | Hung requests causing cascading load | Enforce timeouts, backoff, and circuit breakers at integration layer |
| Plugin cannot be disabled independently | Broad blast radius | Isolate deployment or design clear rollback |

## 13. Lab Exercise: Vetting a DevOps Plugin

**Scenario:** DEVOPS_BACKSTAGE wants to integrate a plugin displaying pipelines and deployments for Components. The plugin includes a frontend page, backend API, and connects to the CI/CD system using a service account.

**Tasks:**

1. Select a plugin from the Backstage Plugin Directory or an internal plugin.
2. Record package names, publisher, repository, license, and package types.
3. Identify supported Backstage release, Node.js, TypeScript, and frontend/backend architecture.
4. Read releases, changelog, issues, pull requests, CI, and security policy.
5. List direct and transitive dependencies; check vulnerabilities and install scripts.
6. Identify permissions declared by the plugin and protected backend endpoints.
7. Build a permission matrix for reading pipelines, reading logs, triggering deployments, and updating configuration.
8. Inspect OAuth scopes/service account and effective permissions in CI/CD.
9. Test installing in staging with minimally scoped credentials.
10. Call APIs directly as an unauthorized user and verify the backend denies access.
11. Check logs, timeouts, retries, rate limits, health, database migrations, and rollback.
12. Score using the scorecard, documenting evidence for each score.
13. Make a decision: pilot, conditional deployment, or reject.
14. Assign an owner and periodic review schedule if accepted.

Record template:

```markdown
# Backstage Plugin Evaluation

## Identity
- Plugin:
- Packages:
- Publisher:
- Repository:
- License:
- Maintainer:
- Backstage release tested:

## Maintenance
- Latest release:
- Changelog:
- Issue/PR response:
- CI and tests:
- Security policy:
- Support commitment:

## Compatibility and dependencies
- Frontend/backend system:
- Peer dependencies:
- Node/TypeScript requirements:
- Direct dependencies:
- Transitive dependencies:
- Vulnerabilities:
- Lockfile changes:

## Permissions and security
- Backstage permissions:
- Resource types:
- Backend enforcement:
- OAuth/API scopes:
- Service account:
- Secrets/configuration:
- Network destinations:
- Data classification:

## Operations
- Database migrations:
- Scheduler/retry:
- Rate limits/timeouts:
- Logs/metrics:
- Scaling:
- Rollback:

## Scorecard
- Functional fit: /5
- Maintenance: /5
- Compatibility: /5
- Dependencies and supply chain: /5
- Permission and security: /5
- Operations: /5
- Weighted score: /100

## Decision
- Decision:
- Hard gates:
- Accepted risks:
- Mitigations:
- Internal owner:
- Review date:
```

### Self-Assessment Criteria

- Accurately identified all packages belonging to the plugin.
- Gathered evidence on maintainers and maintenance status.
- Verified compatibility and release skew.
- Checked direct and transitive dependencies.
- Created a permission matrix by action/resource.
- Verified backend enforcement and credential scope.
- Evaluated trust boundaries, secrets, and network access.
- Prepared staging, monitoring, rollback, and ownership plans.
- Scorecard backed by evidence and clear hard gates.

## 14. Connecting to DEVOPS_BACKSTAGE Capabilities

A plugin vetting process helps the DEVOPS_BACKSTAGE ecosystem grow while keeping risks under control:

- **Software Catalog:** admit only organization-approved plugins into the tool catalog and attach operational owners.
- **Software Templates:** standardize integration config, secret references, and permission policies when scaffolding services.
- **TechDocs:** store installation, operation, troubleshooting guides, and plugin adoption decisions.
- **Search:** help developers find approved plugins, documentation, and guides.
- **Identity and Permissions:** separate data read permissions, action execution, and target system access.
- **CI/CD and cloud integrations:** constrain service accounts, network scope, and deployment privileges.
- **Platform governance:** track maintainers, dependencies, security advisories, compatibility, and plugin lifecycles.

A plugin should only be considered part of the developer portal once the organization clearly understands its origin, capabilities, dependencies, permissions, and operations. The scorecard helps compare choices; technical evidence and internal owners sustain that decision after installation.

## References

Official Backstage documentation:

- [Plugin Directory](https://backstage.io/plugins/): discovering plugins, categories, core features, and notes on self-vetting third-party plugins.
- [Backend System](https://backstage.io/docs/backend-system/): plugin, module, service architecture, and installation.
- [Backend Plugins](https://backstage.io/docs/backend-system/architecture/plugins/): independent plugin principles, network communication, configuration, and scalability.
- [Backstage Threat Model](https://backstage.io/docs/overview/threat-model/): trust model, operator responsibilities, plugin access, secrets, database, and URL reader.
- [Release & Versioning Policy](https://backstage.io/docs/overview/versioning-policy/): Backstage releases, skew policy, package versions, and release stages.
- [Keeping Backstage Updated](https://backstage.io/docs/getting-started/keeping-backstage-updated/): upgrading packages, dependencies, and lockfiles.
- [Permission Concepts](https://backstage.io/docs/permissions/concepts/): permissions, policies, enforcement, resources, and conditional decisions.
- [Permission Framework Overview](https://backstage.io/docs/permissions/overview/): how plugins declare permissions and backends enforce authorization.
- [Getting Started with Permissions](https://backstage.io/docs/permissions/getting-started/): identity resolvers, policy modules, and permission framework configuration.
- [Integrating with the Permission Framework](https://backstage.io/docs/next/golden-path/plugins/integrations/permissions/): guide to integrating permissions in plugins.
