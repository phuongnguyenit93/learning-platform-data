# Reviewing Community or Internal Plugins Before Upgrading

## 1. Why Must Plugins Be Reviewed Before an Upgrade?

In the **DEVOPS_BACKSTAGE** module, learners build a developer portal with Backstage, combining Software Catalog, ownership metadata, Software Templates, and TechDocs into a self-service experience. The portal also integrates DevOps plugins, identity, and internal systems. Therefore, upgrading Backstage is not just changing core package versions: a single change can impact frontend extensions, backend APIs, Catalog processing, permissions, configuration, data, and self-service workflows.

Community plugins may be maintained outside the Platform team; internal plugins may depend on organization-specific APIs or services. Both can lose compatibility when Backstage changes APIs, backend architecture, package exports, or config schemas. A plugin that still builds successfully can also fail at startup or return incorrect data at runtime.

Before upgrading, evidence-based decisions are required:

1. Which plugins are in use and how critical are they?
2. Who is responsible for maintaining each plugin?
3. Is the plugin actively maintained, released, and supported?
4. Are the license and software supply chain acceptable?
5. Is the plugin compatible with the target Backstage release?
6. Are the frontend and backend architectures compatible?
7. Have config, permissions, data contracts, or migrations changed?
8. Are there unresolved CVEs or security risks?
9. Which tests prove the plugin works after the upgrade?
10. If something fails, can it be rolled back safely?

This lesson covers how to inventory and evaluate community and internal plugins, build a compatibility matrix, inspect release notes and dependency graphs, test upgrades in an isolated environment, and record decisions to keep, upgrade, replace, or remove a plugin.

After completing this lesson, learners will be able to:

- Catalog plugins and determine their criticality levels.
- Assess project health, maintainers, licenses, and release cadences.
- Review dependencies, peer dependencies, and API compatibility.
- Distinguish frontend plugins, backend plugins, and integration services.
- Evaluate changes in config, permissions, schemas, and data contracts.
- Inspect CVEs, provenance, SBOMs, and package sources.
- Design a test matrix and upgrade rehearsal.
- Choose strategies to upgrade, replace, or self-maintain a plugin.
- Build a rollback plan and decision record.
- Reach conclusions backed by an owner, evidence, and acceptance criteria.

## 2. Scope of Plugins to Review

### 2.1. Community Plugins

Community plugins are usually developed in the open, published via public package registries, and maintain separate issue trackers and repositories. The benefit is reusing community effort and receiving shared improvements. The risk is that release schedules, issue responsiveness, and support levels are not fully within the organization's control.

Verify:

- Official repository and package name.
- Current maintainers.
- Release history and changelog.
- Issue/PR backlog.
- Compatibility statements.
- License.
- Dependency tree.
- Security advisories.
- Deprecation processes.
- Feasibility of forking or replacing if the project becomes unmaintained.

Download counts or GitHub stars do not prove that a plugin is actively maintained or compatible with the target Backstage release.

### 2.2. Internal Plugins

Internal plugins may reside in the Backstage monorepo or in a separate organizational repository. The Platform team controls the roadmap and source code, yet maintenance ownership must be clearly assigned.

Verify:

- Business owner and technical owner.
- Repository, build pipeline, and package publishing.
- API contracts with internal services.
- Backstage APIs consumed by the plugin.
- Whether the team has capacity to maintain it post-upgrade.
- Test coverage and staging environment.
- Secrets, service identities, and permissions.
- Operational documentation and incident history.
- Handover process if an owner leaves the team.

An internal plugin is not automatically safer than a community plugin. It can still rely on deprecated APIs, vulnerable dependencies, or overly broad permissions.

### 2.3. Components to Inspect

| Component | Examples | Upgrade Risks |
|---|---|---|
| Frontend plugin | Catalog card, CI status tab | Extension/API/UI incompatibilities |
| Backend plugin | Git integration, deployment API | Backend architecture, service APIs, routes |
| Full-stack plugin | Kubernetes, Scaffolder integration | Frontend/backend contract mismatch |
| Custom action | Internal Scaffolder action | Input/output schemas, authorization |
| Catalog processor/provider | Entity synchronization | Entity schemas, ingestion behavior |
| TechDocs integration | Generator/publisher | Build runtime, storage, config |
| Shared library | UI components, API clients | Peer dependencies and duplicate packages |
| Proxy/integration | Calls to external systems | Endpoints, credentials, TLS, network |

Do not inspect only packages named as plugins. Review all supporting packages, custom actions, processors, providers, shared libraries, and related configuration.

## 3. Creating an Inventory and Determining Criticality

### 3.1. Gathering the Inventory

Compile the list from package manifests, lockfiles, app registration, and backend registration. Cross-check against plugins actually active in production; a package present in the repository is not necessarily mounted or actively used.

The inventory should include:

- Plugin/package name.
- Current version.
- Source: community, vendor, or internal.
- Repository/registry.
- Frontend/backend/both.
- Owner.
- Capability provided.
- Related entity kinds or workflows.
- Downstream dependencies.
- Config keys and secrets.
- Permission scopes.
- Criticality.
- Test coverage.
- Last successful upgrade.
- Planned target version.

### 3.2. Classifying Criticality

Four tiers can be used:

| Level | Meaning | Examples |
|---|---|---|
| Critical | Portal or core workflows cannot operate if the plugin fails | Identity/auth, catalog core path, provisioning actions |
| High | Many teams depend on it; major impact on developer workflows | Kubernetes, CI/CD, Scaffolder publish |
| Medium | Workaround exists, though efficiency drops | Dashboards, repository metadata cards |
| Low | Few users; does not affect primary flows | Experimental plugins or minor utilities |

Criticality should be based on impact, consumer count, dependency depth, and workaround availability—not just the plugin name.

### 3.3. Dependency Map

Map relationships between plugins and systems:

~~~mermaid
flowchart TD
    Portal["Backstage Portal"] --> Catalog["Software Catalog"]
    Portal --> Scaffolder["Software Templates"]
    Portal --> Docs["TechDocs"]
    Portal --> Identity["Identity Provider"]
    Catalog --> Git["Git Provider"]
    Scaffolder --> Git
    Scaffolder --> CI["CI/CD"]
    Docs --> Storage["Object Storage"]
    K8sPlugin["Kubernetes Plugin"] --> K8sAPI["Kubernetes API"]
    CIPlugin["CI Plugin"] --> CI
    Portal --> K8sPlugin
    Portal --> CIPlugin
~~~

A dependency map helps determine blast radius. For example, an identity API change can impact multiple plugins even if only one package is upgraded.

### 3.4. Determining Blast Radius

For each plugin, ask:

- Does the plugin execute on every portal request?
- Does the plugin handle entity ingestion?
- Does the plugin create repositories or provision resources?
- Does the plugin have access to read secrets or workload metadata?
- Does the plugin mutate data or call APIs with side effects?
- If the plugin fails, can the portal still boot?
- Can the plugin be disabled independently?
- Is there a fallback or manual workaround?

Plugins with side effects require deeper verification than read-only display plugins.

## 4. Evaluating Community Plugin Health

### 4.1. Maintainers and Ownership

Check:

- Whether primary maintainers are active.
- Whether multiple maintainers have review and release permissions.
- Whether issues and PRs receive regular responses.
- Whether a security issue triage process exists.
- Whether a roadmap or release notes are published.
- Whether the bus factor is dangerously low.
- Whether contribution guidelines and support channels exist.

Do not rely on a single metric such as last commit date. A stable project may have few commits due to low churn; however, lack of security responsiveness or compatible releases remains a risk.

### 4.2. Release Cadence and Compatibility

Review:

- Latest release date.
- Release frequency.
- Version support policy.
- Supported Backstage release range.
- Whether changelogs highlight breaking changes.
- Whether migration guides are provided.
- Whether patch releases exist for bugs and security fixes.
- Whether packages are built from source matching release tags.

A plugin released yesterday is not guaranteed to be compatible with the latest Backstage release. Verify via peer dependencies, source code, and tests.

### 4.3. Issues and Pull Requests

Analyze the backlog:

- Issues related to the target version.
- Runtime bugs and regressions.
- Security issues.
- Breaking API changes.
- Whether compatibility-fix PRs have been merged.
- Whether open PRs represent mandatory patches.
- Whether official workarounds exist.

If a plugin has many open issues yet maintainers actively triage them, it may still be healthy. Conversely, few issues with zero responses is a warning sign.

### 4.4. License and Usage Rights

Verify:

- License of the primary package.
- Licenses of transitive dependencies.
- Attribution and notice obligations.
- Binary/source distribution conditions.
- Rights to modify and fork.
- Compatibility with organizational legal policies.

Do not infer the license solely from a README or package name. Read the `LICENSE` file and inspect dependency licenses per organizational procedures. If a license is unclear or contains incompatible terms, escalate to Legal/OSS governance review.

### 4.5. Bus Factor and Contingency Planning

If only one maintainer knows how to publish releases, the project has a low bus factor. Mitigate this risk via:

- An internal fork with a designated owner.
- Version pinning and artifact mirroring.
- Build and release documentation.
- Contract tests.
- A tracked patch queue.
- Alternative replacements.
- Commercial support contracts if needed.

Forking introduces ongoing maintenance responsibility; never treat forking as a zero-cost risk removal.

## 5. Evaluating Internal Plugins

### 5.1. Clear Ownership

Every internal plugin requires:

- Product owner.
- Technical maintainer.
- Backup maintainer.
- Repository owner.
- Release approver.
- On-call/escalation path.
- Dependency owner.
- Security contact.

Without accountable owners, a plugin should not be considered production-ready merely because its code currently runs.

### 5.2. Source and Build Reproducibility

Verify:

- Managed source repository.
- Branch protection and code review.
- CI pipeline.
- Lockfile.
- Build artifact provenance.
- Package versioning.
- SBOM.
- Test results.
- Release notes.
- Artifact registry and retention.

You should be able to rebuild from the same source revision and dependency lock and verify reproducible output. If builds are not reproducible, identify the source of variance before upgrading.

### 5.3. Internal API Contracts

Internal plugins typically call internal services. Review:

- Endpoints and API versions.
- Request/response schemas.
- Timeouts and retries.
- Authentication and authorization.
- Rate limits.
- Idempotency.
- Error semantics.
- Data classification.
- Deprecation windows.
- Consumer compatibility.

Upgrading a plugin may simultaneously alter API clients or contracts. If the backend service is also upgrading, separate the changes so you know which side caused any regression.

### 5.4. Testability

At minimum, a plugin needs:

- Unit tests for business logic.
- Contract tests for downstream APIs.
- Integration tests for Backstage APIs.
- Permission tests.
- Config schema tests.
- Frontend component/route tests if it has a UI.
- Smoke tests in a real app.
- Negative tests for unauthorized or invalid inputs.

UI snapshot tests alone do not prove that the backend plugin and downstream integrations work.

## 6. Compatibility with the Target Backstage Release

### 6.1. Defining the Target Release

Record:

- Backstage app baseline.
- Target release or package set.
- Node.js version.
- Package manager and version.
- Frontend framework/toolchain per the app.
- Backend architecture.
- Catalog/Scaffolder/TechDocs package versions.
- Plugin versions.
- Lockfile.

Backstage packages can be released independently along a release line. Do not assume all packages share the exact same version number or must match numerically.

### 6.2. Peer Dependencies and Package Compatibility

Inspect package metadata to see which versions the plugin requires for:

- `@backstage/core-plugin-api`.
- `@backstage/catalog-model`.
- `@backstage/plugin-catalog-react`.
- `@backstage/backend-plugin-api`.
- `@backstage/frontend-plugin-api` or related extension APIs.
- Scaffolder/TechDocs API packages.
- Shared UI packages.

The exact list depends on the plugin. Only inspect packages actually declared in the plugin's `dependencies` or `peerDependencies`.

### 6.3. Compatibility Matrix

Build a matrix:

| Component | Current Version | Target Version | Compatibility Evidence | Status |
|---|---|---|---|---|
| Backstage app | | | Release notes / build | |
| Frontend plugin | | | Peer deps / API | |
| Backend plugin | | | Backend API / startup | |
| Shared library | | | Peer deps / typecheck | |
| Custom action | | | Scaffolder contract | |
| Catalog provider | | | Entity processing test | |
| TechDocs integration | | | Build/publish test | |
| Node/package manager | | | Engine support | |

Use statuses: `PASS`, `FAIL`, `UNKNOWN`, or `NOT_APPLICABLE`. `UNKNOWN` is not `PASS`; it requires an owner and verification steps.

### 6.4. Checking for Duplicate Packages

Multiple versions of shared Backstage packages can cause type identity mismatches, bloated bundles, or inconsistent contexts/APIs.

Use the package manager to inspect the dependency tree. With Yarn:

~~~bash
yarn why @backstage/core-plugin-api
yarn why @backstage/backend-plugin-api
yarn why @backstage/catalog-model
~~~

You can use version-checking commands provided by the current release's Backstage CLI. Check CLI help before running; commands may vary across versions.

Do not delete the lockfile or run blanket deduplication just to silence warnings. Analyze package paths, peer dependencies, and compatibility before making changes.

## 7. Reviewing Frontend Plugins

### 7.1. Extension APIs

Frontend plugins may use routes, entity page extensions, sidebar items, API refs, and component extensions. Backstage may change how extensions are declared between releases.

Review:

- Whether import paths still exist.
- Whether plugin exports remain compatible.
- Whether extension points are supported.
- Whether route bindings are correct.
- Whether entity page tabs target the right entity kinds.
- Whether API refs and contexts have matching types.
- Whether UI component packages have compatible peer dependencies.
- Whether permission integration still works.

### 7.2. Build and Runtime

Verify:

- TypeScript typecheck.
- Linting.
- Unit tests.
- Frontend production build.
- Browser console errors.
- Route navigation.
- Loading, error, and empty states.
- Basic accessibility.
- API request and response handling.

A passing build only proves compilation/bundling succeeds; smoke test against a running portal.

### 7.3. Backend API Contracts

If the frontend plugin calls a backend plugin:

- Have paths changed?
- Have request/response schemas changed?
- Have error code semantics changed?
- Has auth header or session propagation changed?
- Has pagination/filtering behavior changed?
- Have timeouts or retries changed?

Frontend and backend should be upgraded in compatible pairs. If a release requires synchronized deployment, document the ordering and supported mixed-version window.

## 8. Reviewing Backend Plugins and Backend Architecture

### 8.1. Backend Architecture

Backstage supports organizing backend plugins under the legacy architecture or the new backend system. Plugins may expose different packages or entry points depending on the architecture.

Review:

- Which architecture the backend app currently uses.
- Whether the plugin supports that architecture.
- Whether a migration guide exists.
- Whether required service APIs are available.
- Whether the plugin registers routes/features properly.
- Whether the config schema has changed.
- Whether startup ordering or dependency injection changed.

Do not mix registration patterns from both architectures in the same app without an explicit adapter or migration plan.

### 8.2. Routers and Service APIs

Check:

- Route mount paths.
- Auth middleware.
- Permission checks.
- Database/service dependencies.
- Logger, metrics, and tracing services.
- Discovery and config services.
- Lifecycle hooks.
- Shutdown behavior.

If a plugin uses deprecated APIs, schedule migration before those APIs are removed. Do not ignore warnings just because the build passes.

### 8.3. Runtime Verification

Post-upgrade, verify:

- Backend startup completes cleanly.
- Plugin startup records are present.
- Routes return expected status codes.
- Health checks show no degradation.
- External endpoints are reachable.
- Tokens and service identities are valid.
- Logs do not leak secrets.
- Permission tests pass.

A running backend process alone does not prove every plugin initialized properly.

## 9. Reviewing Configuration Before Upgrading

### 9.1. Config Schemas

Read the config schema of the new plugin version. Compare:

- Added, removed, or renamed keys.
- Required fields.
- Default values.
- Type changes.
- Secret references.
- URL/path formats.
- Environment overlays.
- Deprecated fields.
- Behavior when fields are omitted.

Legacy configuration may parse cleanly while new defaults alter runtime behavior. Inspect semantic changes, not just YAML syntax.

### 9.2. Config Migration

Create a mapping table:

| Old Config | New Config | Change | Migration Action | Owner |
|---|---|---|---|---|
| | | | | |

If a key is removed, identify its replacement and removal deadline. If new config requires a secret, provision it in the secret store and verify runtime injection prior to deployment.

### 9.3. Keep Secrets Out of Diffs

When reviewing config:

- Review secret references/names only.
- Never copy secret values into PRs.
- Never print full resolved configs in CI logs.
- Never attach HAR files or debug dumps containing tokens.
- Run secret scanners.
- Verify credential rotation if token scopes changed.

## 10. Reviewing Permissions and Identity

### 10.1. Permission Model

A plugin may use the Backstage permission framework or call downstream authorization directly. Check:

- Whether permission names or refs changed.
- Whether resource types changed.
- Whether policy evaluators are invoked.
- Whether frontend hide/show aligns with backend enforcement.
- Default behavior when no policy is configured.
- Deny-by-default behavior and error handling.
- Audit events.

Hiding a button in the frontend never replaces backend permission enforcement.

### 10.2. Identity Mapping

If the upgrade affects identity APIs:

- User entity mapping.
- Group membership.
- Ownership relations.
- Token claims.
- Service identity.
- Session behavior.
- Permission caching.
- Logout and session invalidation.

A group mapping change can lock users out or expose data outside their scope.

### 10.3. Negative Tests

Alongside valid user tests, test:

- Users outside the authorized team.
- Users removed from a group.
- Expired tokens.
- Wrong-audience tokens.
- Users lacking action permissions.
- Resources in another namespace.
- Anonymous/unauthenticated requests.

Expected behavior must be a safe denial without leaking data or internal details.

## 11. Data Contracts, Catalog, and Migrations

### 11.1. Catalog Entity Schemas

Check whether the plugin reads or writes:

- Kinds.
- Namespaces.
- Entity references.
- Annotations.
- Labels.
- Relations.
- Processor metadata.
- Location references.

A plugin update may require new annotations or change how entities are resolved. Test against both legacy and updated entities.

### 11.2. Catalog Processors and Providers

When upgrading a catalog processor or provider:

- Ingestion behavior.
- Refresh intervals.
- Error handling.
- Entity deletion and orphan behavior.
- Duplicate entity resolution.
- Ownership mapping.
- Rate limits.
- Permissions and source trust.
- Processor ordering and dependencies.

Test on catalog fixtures or in staging. Never use the production catalog as a proving ground for unverified schema migrations.

### 11.3. Database Migrations

Backend plugins may use dedicated databases or shared schemas. Check:

- Migration files.
- Migration ordering.
- Backward compatibility.
- Data backfills.
- Locking and downtime.
- Rollback support.
- Backup/PITR.
- Mixed-version access.

Destructive migrations require dedicated procedures. Consider expand-contract: add a compatible schema, deploy new code, backfill, switch reads/writes, and contract in a subsequent release.

### 11.4. Event and API Contracts

If a plugin emits events or calls internal APIs:

- Event schema versioning.
- Consumer compatibility.
- Required/optional fields.
- Error semantics.
- Idempotency.
- Retry behavior.
- Webhook signatures.
- Rate limits.
- Deprecation windows.

Do not assume upgrading the plugin and downstream service simultaneously is safe if producers and consumers can run different versions.

## 12. Security and Supply Chain Review

### 12.1. Package Provenance

Verify:

- Packages come from approved registries.
- Repository/source mappings are legitimate.
- Versions and integrity hashes match.
- Maintainer/publisher identities are trustworthy.
- Build provenance where available.
- Signatures/attestations per policy.
- SBOMs.
- Dependency lockfiles.

Watch out for typosquatting or package names resembling official plugins. Never install a package based solely on search results or display names.

### 12.2. Vulnerability Review

Check:

- Direct dependency CVEs.
- Transitive dependency CVEs.
- Severity and exploitability.
- Runtime reachability.
- Fixed versions.
- Workarounds.
- Exposure of backend endpoints.
- Project/plugin security advisories.

Do not assess CVEs by CVSS score alone. Check whether the plugin executes the vulnerable code path and whether the service is exposed. However, never ignore critical vulnerabilities simply because no public exploit is known.

### 12.3. Permissions and Secrets

Plugins require least privilege:

- Git read instead of write if only displaying source.
- Namespace-scoped Kubernetes read-only if only observing workloads.
- CI status read if only viewing pipelines.
- Scaffolder publish credentials scoped only to actions creating repositories.
- No secrets embedded in frontend bundles.
- Tokens with expiration, rotation, and auditing.

If a plugin demands broader permissions than its purpose requires, re-evaluate or replace the integration.

### 12.4. SSRF and Outbound Requests

Plugins accepting URLs from user input or entity metadata can introduce SSRF risks. Review:

- URL allowlists.
- Scheme/host validation.
- Blocking private IPs and metadata endpoints.
- Redirect policies.
- DNS rebinding considerations.
- Timeouts and response size caps.
- Egress firewalls.
- Credential forwarding rules.

Never allow backend plugins to fetch arbitrary URLs or forward credentials to untrusted hosts.

### 12.5. License and Security Gates

Block plugin promotion if:

- The license is unidentified or unapproved.
- Package provenance is suspicious.
- Critical security findings lack remediation plans.
- Secret scopes exceed requirements.
- No accountable owner exists.
- The plugin accesses sensitive data without a clear permission model.

## 13. Evaluating Breaking Changes and Deprecations

### 13.1. Reading Changelogs and Migration Guides

Focus on:

- Removed/renamed exports.
- API deprecations.
- Backend architecture migrations.
- Config key changes.
- Database migrations.
- Permission changes.
- Entity schema changes.
- Node/runtime requirements.
- Plugin extension changes.
- Security default changes.

Document every change that could affect the app—not just the highlights section.

### 13.2. Deprecation Timeline

Maintain a table:

| API/Config/Package | Deprecated Since | Planned Removal | Affected Plugins | Migration Owner |
|---|---|---|---|---|
| | | | | |

Prioritize migrating deprecated APIs before upgrading to the release that removes them. Do not wait until builds break to look for replacements.

### 13.3. Semver Does Not Replace Compatibility Testing

Semver communicates intended changes, yet not every plugin ecosystem adheres to it with the same rigor. Internal packages may publish imprecise versions; plugins may declare broad peer dependencies without testing against the target release.

Treat semver as an initial signal, then verify via source inspection, release notes, and tests.

## 14. Designing a Pre-Upgrade Test Matrix

### 14.1. Testing by Layer

| Layer | Test | Expected Result |
|---|---|---|
| Install | Dependency resolution | No unexpected conflicts |
| Build | Frontend/backend build | Build passes |
| Type | Typecheck | No API/type mismatches |
| Config | Schema validation | Config valid |
| Startup | Plugin initialization | Zero startup errors |
| Catalog | Entity/annotation processing | Entities and relations accurate |
| Frontend | Routes/cards/tabs | Render and navigate properly |
| Backend | Plugin API | Status codes and schemas accurate |
| Auth | Positive/negative tests | Allow/deny decisions accurate |
| Integration | Downstream contract | Request/response valid |
| Data | Migration/backfill | Integrity preserved |
| Performance | Latency/resources | Within SLOs |
| Security | Scans/permissions | Zero blockers |
| Recovery | Rollback | Restores within RTO |

### 14.2. Test Fixtures

Create representative fixtures:

- Entities with complete annotations.
- Entities missing annotations.
- Entities with unresolved owners.
- Authorized users.
- Unauthorized users.
- Successful downstream responses.
- Downstream timeouts and 401/403/429/5xx responses.
- Valid configs and configs missing required fields.
- Pre- and post-migration datasets.

Fixtures ensure identical test conditions across current and target versions.

### 14.3. Contract Tests

Contract tests verify that the plugin and downstream systems agree on schemas and semantics. Cover:

- API response shapes.
- Error codes.
- Pagination.
- Webhook payloads.
- Entity references.
- Template inputs/outputs.
- Permission decisions.
- Migration compatibility.

Contract tests do not replace end-to-end tests, but they catch API drift early.

## 15. Controlled Upgrade Workflow

### 15.1. Preparation

1. Lock the Backstage target release.
2. Pin Node and package manager versions.
3. Create a dedicated upgrade branch.
4. Save baseline package manifests and the lockfile.
5. Inventory plugins and owners.
6. Read release notes and migration guides.
7. Complete the compatibility matrix.
8. Perform security and license reviews.
9. Prepare test fixtures.
10. Define the rollback path.

### 15.2. Upgrading on a Branch

- Upgrade the Backstage package set per the release instructions.
- Upgrade compatible plugins according to the dependency graph.
- Update backend registrations if required.
- Update config schemas and environment overlays.
- Update custom extensions and actions.
- Keep diffs focused and reviewable.
- Avoid upgrading unrelated dependencies.

### 15.3. Local/CI Validation

Run the repository's actual scripts. Common commands include:

~~~bash
yarn install --immutable
yarn lint
yarn test --watchAll=false
yarn tsc
yarn build:all
~~~

Script names depend on the template and package manager. Inspect `package.json` scripts before running; do not assume every Backstage app has these exact scripts.

### 15.4. Staging Rehearsal

Deploy to staging with production-like configuration:

- Test identity provider.
- Representative catalog fixtures/data.
- Git integration sandbox.
- Kubernetes sandbox.
- Test TechDocs storage.
- Sandbox template publish repositories.
- Equivalent permission policies.
- Monitoring and alerts.

Verify end-to-end workflows, not just the home page.

### 15.5. Canary or Phased Rollout

If the architecture allows, expose the new portal to the platform team first or use a dedicated canary environment/cohort. Measure:

- Startup errors.
- Plugin API errors.
- Auth and permissions.
- Catalog processing.
- Scaffolder success rates.
- TechDocs builds and publishing.
- Downstream integrations.
- Latency and resource consumption.

Do not open access to all developers until the pilot group verifies critical workflows.

## 16. Deciding to Keep, Upgrade, Replace, or Remove

### 16.1. Decision Matrix

| Condition | Recommended Decision |
|---|---|
| Maintained, compatible, secure, tests pass | Upgrade |
| Breaking changes exist with clear migration and ready owner | Upgrade with migration |
| Legacy plugin still critical, license permits forking | Maintain internal fork |
| Unmaintained with a strong alternative | Replace |
| Overlaps capabilities with a better-supported plugin | Consolidate |
| Rarely used, non-critical, no owner | Deprecate/remove |
| Unmitigable security or license blocker | Reject/remove |
| Compatibility unclear | Hold pending evidence |

### 16.2. Weighted Scoring to Support Decisions

Score 1–5 across:

- Compatibility.
- Maintenance health.
- Security.
- License.
- Test coverage.
- Operational ownership.
- Business value.
- Migration effort.

Example weights:

| Criterion | Weight |
|---|---:|
| Compatibility | 20% |
| Security/supply chain | 20% |
| Maintenance health | 15% |
| Ownership/support | 15% |
| Test coverage | 10% |
| Business value | 10% |
| Migration effort | 10% |

Total score:

~~~text
weighted_score = sum(criteria_score × criteria_weight)
~~~

Scores assist comparison only. A hard gate—such as an unapproved license, critical vulnerability, or missing least-privilege enforcement—blocks promotion regardless of total score.

### 16.3. UNKNOWN Is Not PASS

If plugin compatibility is unknown:

- Mark it `UNKNOWN`.
- Assign a verification owner.
- Create a test or spike.
- Set a deadline.
- Exclude from production upgrades until hard requirements are confirmed.

Never turn lack of evidence into a positive assessment.

## 17. Rollback and Recovery Plan

### 17.1. Rollback Is More Than Reverting `package.json`

Preserve:

- Previous source commit.
- Previous lockfile.
- Previous build artifact.
- Previous config.
- Plugin registrations.
- Secret references and credential compatibility.
- Database schema compatibility.
- Entity/data migration plans.
- Runtime image.
- Deployment manifests.

If a plugin migration altered databases or external resources, code rollback alone may be insufficient.

### 17.2. Compatibility Window

If old and new Backstage instances run concurrently:

- Identify shared schemas and contracts.
- Never allow both to execute destructive migrations concurrently.
- Synchronize feature and config state.
- Ensure downstream APIs support both versions.
- Define handling for in-flight tasks and sessions.
- Prepare a routing/cutover plan.

### 17.3. Rollback Gates

Roll back when:

- The portal fails to start or a critical plugin fails.
- Authentication or authorization behaves incorrectly.
- Data exposure or permission regressions occur.
- Widespread Catalog processing errors appear.
- Templates generate invalid artifacts or unintended side effects.
- TechDocs fails to publish or serve within SLA.
- Error rates or latency breach guardrails.
- No safe workaround exists.

### 17.4. Recovery Verification

After rollback:

1. Verify portal version and package lock.
2. Check plugin startup.
3. Verify auth and permissions.
4. Check Catalog and entity relations.
5. Verify template workflows.
6. Check TechDocs.
7. Check downstream integrations.
8. Verify data integrity.
9. Check alerts and error rates.
10. Record the incident/release decision.

## 18. Upgrade Decision Record

Every plugin requires a reviewable decision record:

~~~markdown
# Plugin Upgrade Decision

## Identity
- Plugin/package:
- Source: Community / Internal / Vendor
- Current version:
- Target version:
- Backstage target:
- Owner:
- Criticality:

## Usage and dependencies
- Capability:
- Consumers:
- Frontend/backend:
- Downstream systems:
- Config/secrets:
- Permissions:
- Data contracts:

## Maintenance and trust
- Maintainers:
- Last release:
- Release cadence:
- License:
- Provenance:
- SBOM:
- Security findings:
- Support status:

## Compatibility
- Peer dependencies:
- Backend architecture:
- Frontend extension API:
- Config schema:
- Migration:
- Contract tests:
- Compatibility status:

## Decision
- [ ] Upgrade
- [ ] Upgrade with migration
- [ ] Hold
- [ ] Fork and maintain
- [ ] Replace
- [ ] Remove

## Evidence and risk
- Test results:
- Known limitations:
- Mitigations:
- Rollback plan:
- Approval:
- Review date:
~~~

Never mark `PASS` after only reading a README without verifying dependencies, configuration, and tests.

## 19. Hands-On Lab: Reviewing Plugins Before a Backstage Upgrade

### Objective

Learners select one community plugin and one internal plugin in a Backstage lab, evaluating maintenance health, compatibility, security, licensing, ownership, and test readiness before upgrading Backstage.

### Preparation

- Sandbox Backstage app.
- One installed community plugin.
- One internal or simulated plugin in the repository.
- `package.json` and lockfile.
- Plugin repository, changelog, and license.
- Selected target Backstage release.
- CI and staging lab.
- Test fixtures for Catalog, Identity, Templates, and TechDocs.
- Do not use production secrets.

### Scenario A — Community Plugin Review

1. Identify the official package and repository.
2. Record current and target versions.
3. Read release notes and changelogs.
4. Inspect maintainers, issues, and PR backlog.
5. Verify the license.
6. Read `peerDependencies`.
7. Check CVEs and the dependency tree.
8. Read migration guides.
9. Score compatibility, maintenance, security, and ownership.
10. Recommend upgrade, hold, fork, replace, or remove.

### Scenario B — Internal Plugin Review

1. Identify the owner and backup maintainer.
2. Inspect the source repository and CI.
3. Check package and API dependencies.
4. Check the backend architecture.
5. Review config schemas and secret references.
6. Review downstream API contracts.
7. Verify permissions and service identities.
8. Verify unit, contract, and integration tests.
9. Evaluate release and build provenance.
10. Document migration and support plans.

### Scenario C — Compatibility Rehearsal

1. Create an upgrade branch.
2. Pin the target Backstage release.
3. Update plugin versions per compatibility evidence.
4. Update backend/frontend registrations if needed.
5. Update configuration.
6. Run install, typecheck, lint, test, and build.
7. Deploy to staging.
8. Run smoke tests for Catalog, Templates, TechDocs, and plugins.
9. Run negative permission tests.
10. Evaluate errors, latency, and logs.

### Scenario D — Decision and Rollback

1. Complete the compatibility matrix.
2. Identify hard gates.
3. Record risks and mitigations.
4. Write the decision record.
5. Rehearse rolling back source, config, and artifacts.
6. Verify database/data compatibility.
7. Finalize owner and approvals.
8. Present the decision to the Platform team.

### Results Table

| Criterion | Community Plugin | Internal Plugin |
|---|---|---|
| Owner/maintainer | | |
| Current/target version | | |
| Backstage compatibility | | |
| Frontend/backend architecture | | |
| Config migration | | |
| Permissions/security | | |
| License/provenance | | |
| Test coverage | | |
| Downstream contracts | | |
| Rollback readiness | | |
| Decision | | |

### Analysis Questions

- Why are download counts insufficient to evaluate a community plugin?
- Why does an internal plugin need both an owner and a backup maintainer?
- How do peer dependencies differ from installed package versions?
- Why is the lockfile critical when verifying dependencies?
- How do legacy and new backend architectures affect plugins?
- Why is passing config parsing insufficient to prove plugin compatibility?
- Which permissions must be checked before upgrading?
- When should you fork a community plugin?
- When should you replace or remove a plugin?
- Why cannot a weighted score override a hard security or license gate?
- How can database migrations cause code rollback to fail?
- What evidence is sufficient to mark compatibility as `PASS`?

### Completion Criteria

- Inventory includes owners, versions, and criticality.
- Dependency map created.
- Community plugin evaluated for maintainers, releases, license, and security.
- Internal plugin has ownership, CI, contracts, and support plan.
- Compatibility matrix includes supporting evidence.
- Config, permissions, and data migrations reviewed.
- Test matrix includes positive and negative cases.
- Staging rehearsal completed.
- Decision record includes decision and risk owner.
- Rollback rehearsed or backed by feasibility evidence.

## 20. Troubleshooting During Plugin Review

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Install conflict | Incompatible peer dependencies | Dependency tree and package metadata |
| Typecheck failure | Changed APIs, exports, or types | Release notes, import paths, package versions |
| Backend fails to start | Plugin registration or service API mismatch | Startup logs and backend architecture |
| Blank frontend route | Extension API/registration changed | App route tree and frontend packages |
| Config schema failure | Changed key, type, or required field | Plugin config schema and migration guide |
| Plugin returns 401/403 | Changed credentials or permissions | Service identity, token scopes, policies |
| Corrupted Catalog data | Changed processor/provider or entity contract | Fixtures, processing status, relations |
| Template task fails | Custom action or input/output contract | Scaffolder task logs and action schemas |
| TechDocs fails to publish | Generator/publisher/runtime incompatibility | Build/publish logs and storage permissions |
| Build passes, runtime fails | Integration/permission/downstream untested | Staging smoke tests and backend logs |
| Security scan fails | Direct/transitive dependency CVE | SBOM, reachability, and fixed version |
| Rollback fails | Migration/config/artifact incompatibility | Previous artifact, schema, and secret state |

## 21. Pre-Approval Checklist for Plugin Upgrades

### Inventory and Ownership

- [ ] Plugin/package accurately identified.
- [ ] Source and repository verified as trustworthy.
- [ ] Current/target versions recorded.
- [ ] Owner and backup maintainer assigned.
- [ ] Criticality and consumers identified.
- [ ] Downstream dependencies mapped.

### Maintenance and Trust

- [ ] Maintainers and release cadence reviewed.
- [ ] Issue/PR backlog evaluated.
- [ ] License verified.
- [ ] Package provenance/integrity checked.
- [ ] SBOM/dependency scan available.
- [ ] Security findings dispositioned.
- [ ] Contingency plan exists if upstream ceases maintenance.

### Compatibility

- [ ] Backstage target release pinned.
- [ ] Peer dependencies align.
- [ ] Frontend extension APIs compatible.
- [ ] Backend architecture compatible.
- [ ] Config schemas and migrations reviewed.
- [ ] Permission/identity behavior tested.
- [ ] Catalog/Scaffolder/TechDocs contracts tested.
- [ ] Database/event/data migrations planned.
- [ ] No unintended duplicate dependencies.

### Validation and Recovery

- [ ] Install, typecheck, lint, test, and build pass.
- [ ] Positive and negative tests pass.
- [ ] Staging rehearsal passes.
- [ ] Performance and error guardrails met.
- [ ] Decision record reviewed.
- [ ] Rollback artifacts, config, and source ready.
- [ ] Data compatibility verified.
- [ ] Owner and approver confirmed.

## 22. Self-Assessment

Learners complete this lesson when they can make evidence-based decisions for one community plugin and one internal plugin prior to a Backstage upgrade. Decisions must clearly explain compatibility, maintenance, security, licensing, ownership, migrations, test coverage, and rollback readiness.

**Pitfalls to avoid:** choosing a plugin purely by popularity; assuming internal plugins are inherently trustworthy; upgrading versions without reading peer dependencies; ignoring lockfiles; mixing backend architectures; checking compilation alone; skipping config, permission, or data migration checks; using force installs to hide conflicts; ignoring licenses or CVEs; and rolling back code without checking schemas or side effects.

The end result is a repeatable plugin review process: knowing which plugins are critical, who owns them, whether target versions are compatible, which risks need mitigation, and what evidence authorizes a safe upgrade.
