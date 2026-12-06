# Assigning Responsibility for Plugin Support and Upgrades

## 1. Lesson Objectives

In the **DEVOPS_BACKSTAGE** module, Backstage combines the **Software Catalog**, ownership metadata, **Software Templates**, and **TechDocs** to deliver a self-service developer experience. The plugin ecosystem lets the portal integrate CI/CD, SCM, Kubernetes, observability, security, and internal systems. However, installing a plugin is only the beginning. To keep a plugin running safely, an organization must know who fixes bugs, who tracks upstream, who verifies compatibility, and who owns deploying upgrades.

A single plugin may involve multiple stakeholders:

- The upstream team or individual maintaining the plugin source code.
- The Platform Engineering team integrating the plugin into Backstage and operating the portal.
- The business/functional owner responsible for configuration, data, and plugin usage.
- The Security team assessing risks, vulnerabilities, and access permissions.
- A commercial vendor, if the plugin accompanies a product or support contract.

These roles do not automatically belong to the same team. Backstage core maintainers, community plugin maintainers, and an enterprise's Backstage operations team have distinct scopes of responsibility. Without clear boundaries from the start, issues get bounced around, plugins go un-upgraded for long periods, or releases ship with no one testing them.

After this lesson, learners will be able to:

1. Identify the upstream maintainer, internal owner, and operator for each plugin.
2. Evaluate provenance, maintenance health, documentation, licensing, and compatibility before installing.
3. Establish a RACI matrix and support tiers for plugins.
4. Maintain a plugin inventory covering owners, versions, dependencies, and support channels.
5. Schedule upgrades aligned with Backstage releases and package versioning policies.
6. Handle breaking changes, security advisories, and unmaintained plugins.
7. Design workflows for issue intake, escalation, rollback, and deprecation.

## 2. Why Must Ownership Be Defined?

A plugin typically consists of frontend packages, backend packages, and shared packages. Some plugins are frontend-only, some provide only a backend module; others span multiple packages or depend on Backstage APIs. Installing a package into an app does not mean upstream will support your enterprise's custom configuration, data, credentials, or infrastructure.

For example, when the Kubernetes tab fails to display workloads:

- Upstream maintainers may be responsible for fixing bugs in the Kubernetes plugin code itself.
- Platform Engineering checks the backend plugin, cluster locator, deployment, and portal logs.
- The Kubernetes/platform infrastructure team checks the API server, RBAC, networking, and cluster credentials.
- Service owners confirm Catalog annotations and workload labels match.

Filing an issue with the plugin author without pinpointing where the fault lies delays resolution. Conversely, if the bug is in upstream code and the Platform team keeps applying local workarounds, the organization ends up maintaining a long-term fork.

Distinguish three questions:

1. **Who owns the code?** The person or team reviewing PRs, publishing packages, and fixing upstream bugs.
2. **Who owns the integration?** The person or team keeping the plugin compatible with the Backstage app, configuration, and enterprise systems.
3. **Who owns operations?** The person or team monitoring availability, incidents, credentials, rollouts, and rollbacks.

## 3. Ownership Layers in the Backstage Ecosystem

### 3.1. Backstage Core Maintainers

Core maintainers and project area maintainers steward the foundational parts of the Backstage project within the repositories/project areas they own. Core Backstage components remain maintained in the main repository to ensure the platform and shared APIs have clear governance points.

When using core plugins or core packages, adopters can report bugs and contribute following upstream processes. However, core maintainers are not automatically responsible for an enterprise's deployment, configuration, database, proxy, or custom integrations.

### 3.2. Community Plugin Maintainers

Backstage Community Plugins defines the **Plugin Maintainer** role recorded via `CODEOWNERS`. For plugins in the `backstage/community-plugins` repository, maintainers are responsible for:

- Reviewing most pull requests for the plugin.
- Responding to GitHub issues related to the plugin.
- Keeping the plugin up to date with Backstage libraries and other dependencies.
- Following review workflows and supporting contributors.

Each plugin may have one or more code owners. This role represents plugin ownership within the community repository; it is not a commercial SLA promise to every adopter of the plugin.

### 3.3. Maintainers of External Plugins

Plugins published from separate repositories, other organizations, or vendors follow their own lifecycles. Users must inspect the README, package metadata, `CODEOWNERS`, release history, issue tracker, and security policy to locate the right point of contact.

Do not infer that a plugin is officially supported simply because it appears in the plugin directory, has high download counts, or is published on npm. The directory helps discover plugins; support levels must be verified through maintainers, repositories, and vendor agreements.

### 3.4. System Integrators and Platform Engineering

The Backstage FAQ identifies the system integrator—typically the organization's infrastructure or platform team—as responsible for maintaining Backstage in the organization's own deployment environment.

In DEVOPS_BACKSTAGE, Platform Engineering typically owns:

- The approved plugin catalog and intake rules for new plugins.
- Backstage app, frontend/backend package, and dependency versions.
- Plugin configuration, proxies, secrets, identity, and permission integrations.
- Builds, deployments, monitoring, incident response, and rollbacks.
- Upgrade schedules, compatibility matrices, and post-upgrade verification.
- Plugin deprecation and replacement processes.

Platform Engineering may delegate parts of the work to internal plugin teams, yet there must still be one ultimate accountable owner for the portal service.

### 3.5. Functional Owners and Security

Service owners or DevOps teams using a plugin own the business meaning of the data, Catalog metadata, entity relations, mappings to source systems, service accounts, access permissions, and user-flow testing.

The Security team advises and governs licensing, dependency provenance, OAuth/token/service account permissions, vulnerabilities, secret handling, and security advisory remediation per internal policy.

## 4. Identifying Owners Before Installing a Plugin

Before promoting a plugin to production, verify its provenance and maintainability:

| Where to check | What to verify |
| --- | --- |
| Backstage Plugin Directory | What problem the plugin solves, which packages and repository are linked |
| Community Plugins documentation | Whether the plugin is in the community repository, its workspace, and ownership |
| Repository README | Installation, configuration, dependencies, limitations, and support channels |
| `CODEOWNERS` | Who is requested for reviews and owns the code |
| GitHub Issues/Discussions | Whether maintainers respond to issues, backlog health, and community support |
| Releases/CHANGELOG | Release cadence, bug fixes, breaking changes, and upgrade paths |
| CI workflows | Whether build, lint, typecheck, unit/integration tests, and release automation exist |
| `package.json` | Package name, version, peer dependencies, Node engine, and license |
| Security policy/advisories | How to report vulnerabilities and past security handling |

### 4.1. Assessing Maintainability

Do not judge a plugin's quality using a single metric. Evaluate holistically:

- **Ownership:** Is there an explicit maintainer or accountable team?
- **Responsiveness:** Are issues and PRs triaged, answered, and reviewed?
- **Release activity:** Are releases shipped compatible with recent Backstage releases?
- **Compatibility:** Does the plugin support the frontend/backend systems your portal runs?
- **Test quality:** Are automated tests and a reliable release pipeline in place?
- **Documentation:** Are installation, configuration, authentication, migration, and troubleshooting documented?
- **Security:** Is there a security policy, dependency scanning, and an advisory channel?
- **License:** Does the license align with organizational legal policy?
- **Exit path:** If upstream stops maintaining it, can the organization fork, replace, or build in-house?

If a critical plugin lacks an owner, has had no releases for a long time, and leaves security issues unanswered, treat it as an operational risk. You can require vendor support, assume internal ownership, maintain a controlled fork, or choose an alternative.

### 4.2. The Plugin Directory Is Not a Support Contract

The plugin directory helps discover packages in the ecosystem. Being listed does not mean the Backstage project guarantees compatibility across every version, provides an issue response SLA, obligates maintainers to fix bugs on an enterprise timeline, or tests against your organization's custom configuration.

Support contacts must be recorded in your enterprise's plugin registry. If you need response-time commitments, escalation paths, or security patch windows, establish an internal agreement or a separate vendor contract.

## 5. Establishing a RACI Responsibility Matrix

RACI distinguishes four roles:

- **R — Responsible:** directly executes the work.
- **A — Accountable:** holds ultimate ownership and approves the outcome.
- **C — Consulted:** consulted prior to decisions.
- **I — Informed:** kept informed.

Reference model for DEVOPS_BACKSTAGE:

| Activity | Platform Engineering | Internal plugin owner | Service owner | Security | Upstream/vendor |
| --- | --- | --- | --- | --- | --- |
| Approve plugin for portal | A/R | C | C | C | I |
| Review code and dependencies | A | R | C | R/C | C |
| Integrate frontend/backend | A | R | C | C | C |
| Configure data and entity mapping | C | C | A/R | I | I |
| Operate Backstage runtime | A/R | C | I | C | I |
| Triage deployment/config failures | A/R | R/C | R/C | C | I |
| Fix bugs in internal plugin code | A | R | C | C | I |
| Fix upstream bugs | C | R (reproduce/PR) | I | C if security-related | A/R per upstream process |
| Plan package upgrades | A | R | C | C | I |
| Test business workflows | C | R/C | A/R | C | I |
| Remediate vulnerabilities | A | R | I | A/R for policy | R if upstream bug |
| Deprecate or replace plugin | A/R | R | C/R migration | C | I |

This matrix is an internal template, not a mandatory Backstage assignment. Each organization must tailor it to its team structure and vendor contracts. What matters is that each activity has one clear accountable owner.

### 5.1. Do Not Conflate Upstream Support with Internal Support

When a plugin fails, the Platform team must identify the failure layer before escalating:

| Failure layer | First owner |
| --- | --- |
| Backstage deployment, ingress, database, runtime | Platform Engineering |
| Plugin config, frontend extensions, backend module wiring | Internal plugin owner/Platform |
| Catalog entities, owners, annotations, source data | Service owner and Catalog owner |
| API/tokens/permissions to external systems | Integration owner and Security |
| Reproducible bug in upstream plugin code | Upstream maintainer or vendor |
| CVE in dependency/plugin | Security with internal plugin owner and Platform |

Upstream maintainers have no obligation to fix an enterprise's configuration or portal deployment. Likewise, Platform should not forward every rendering issue upstream without first reproducing the bug in the plugin itself.

## 6. Plugin Inventory: A Single Source of Ownership Truth

Once a portal hosts many plugins, ownership cannot live in the memory of a few engineers. Maintain a centralized inventory, managed as operational documentation or as Catalog entities.

Each record should contain:

| Field | Contents |
| --- | --- |
| Plugin ID | ID used in Backstage |
| Package(s) | Frontend/backend/common package names |
| Source repository | Upstream or internal repository URL |
| Origin | Core, community, vendor, or internal |
| Installed version | Version currently running in production |
| Target version | Planned upgrade version |
| Backstage compatibility | Verified release range or peer dependencies |
| Frontend/backend pair | Which packages must be upgraded together |
| Upstream maintainer | Team/code owner/support channel |
| Internal technical owner | Team responsible for integration and upgrades |
| Business owner | Team using and validating functionality |
| Support tier | Organization-defined support level |
| Last verified | Date of most recent compatibility verification |
| Last upgrade | Date of most recent production upgrade |
| Security status | Open advisories/CVEs and remediation due dates |
| Exit plan | How to replace, fork, or remove |

### 6.1. Inventory Example

| Plugin | Origin | Internal owner | Support tier | Items to watch |
| --- | --- | --- | --- | --- |
| Kubernetes | Backstage core | Platform Engineering | Supported | RBAC, cluster auth, frontend/backend versions |
| Tech Radar | Community plugin | Developer Experience | Community-backed | Maintainers, release notes, compatibility |
| Release Insights | Internal | DevOps Enablement | Supported | API contract, tests, owner rotation |

Team names and support tiers in this table are illustrative. Organizations must verify real owners before promoting plugins to production.

### 6.2. Putting Ownership into the Software Catalog

You can model a plugin as a Component in the Catalog so ownership, lifecycle, and documentation are managed alongside other components:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: backstage-plugin-release-insights
  title: Release Insights Plugin
  description: Displays release information from internal CI/CD systems
  tags:
    - backstage-plugin
    - internal
  links:
    - url: https://git.example.com/platform/release-insights
      title: Source repository
    - url: https://docs.example.com/platform/release-insights
      title: Operations guide
spec:
  type: library
  lifecycle: production
  owner: group:platform-engineering
~~~

This example represents the internal owner of a package. To store additional metadata such as upstream maintainer, support tier, version, or review date, an organization can extend metadata/annotation conventions under an internal schema and enforce consistency with policies. Do not treat such custom fields as standard Backstage annotations.

## 7. Designing Support Tiers for Plugins

Backstage does not assign SLAs to plugins automatically. Support tiers are an internal policy communicating Platform Engineering's level of commitment to users.

| Tier | Meaning | Minimum requirements |
| --- | --- | --- |
| **Supported** | Plugin serves a core portal capability and has an internal owner | Internal owner, CI, tests, ops docs, security review, upgrade cadence, and escalation |
| **Community-backed** | Maintained by community/vendor; integrated and tracked internally | Verified upstream maintainer, compatibility tests, internal contact, bug reporting workflow |
| **Experimental** | Trial plugin or low criticality | Trial owner, limited environment, clear notice, and review/deprecation date |

Support tier is independent of origin. A community plugin can be classified as Supported if Platform assumes ownership, writes tests, maintains a fork, or holds a vendor contract. Conversely, a core plugin still needs an internal operator responsible for deployment and configuration.

### 7.1. Defining Response Targets

For each tier, an organization can define timelines for issue acknowledgment, triage and severity assignment, providing workarounds, reporter status updates, vulnerability remediation deadlines, and deprecation notice periods. Specific numbers must be agreed upon in internal policy or contracts. Do not assign those response targets to upstream maintainers unless they have committed to them.

## 8. Understanding Versioning Before Upgrading

Backstage distinguishes two version layers:

1. **Backstage release:** the set of core packages verified to work together. The `main` release line ships monthly; the `next` release line ships weekly to preview upcoming changes.
2. **Package version:** each individual package uses Semantic Versioning (SemVer), independent of the Backstage release number.

An application can use multiple packages with differing version strings. Do not assume all `@backstage/*` packages share the exact same version string; follow the release policy and dependency constraints.

### 8.1. Key Version Skew Principles

According to the Backstage Release & Versioning Policy:

- Packages in the App Core group within the same setup must belong to the same Backstage release.
- App Core must be at the same or a newer release than Plugin Core and the plugin's transitive dependencies.
- For a given plugin, its Plugin Core/Library packages must align with the same Backstage release.
- Corresponding frontend and backend plugins must be on the same release.
- When upgrading a frontend/backend pair, the backend must be deployed before or simultaneously with the frontend.

This is especially important for full-stack plugins. A newer frontend may call APIs or expect response shapes not yet supported by an older backend.

### 8.2. API Release Stages

Package exports may be tagged:

- `@public`: stable API, importable from the package's main entry point.
- `@beta`: beta-stage API, typically imported via `/beta` or `/alpha` subpaths depending on the package.
- `@alpha`: rapidly changing API carrying higher compatibility risk.

When a plugin uses Backstage alpha/beta APIs, framework upgrades may require code changes even without a major package bump. Check release stages in API reports and changelogs before adopting them.

### 8.3. Reading Changelogs and Dependencies

Before upgrading, check breaking changes in changelogs, peer dependencies, Node.js and TypeScript engine requirements, frontend/backend package pairs, API release stages, and whether the plugin requires new configuration, migrations, or permissions.

Do not rely solely on the package manager installing dependencies cleanly. Clean installation does not prove the plugin runs properly inside your Backstage app.

## 9. Controlled Plugin Upgrade Workflow

### 9.1. Step 1 — List Changes

From the inventory, identify plugins needing upgrades and the driver: security advisory/CVE, bug fix, required feature, new Backstage core release, end-of-life dependency, or upstream dropping support for older versions.

Record current version, target version, release notes, dependency tree, and testing owner.

### 9.2. Step 2 — Check Compatibility

Read the README, changelog, peer dependencies, migration guides, and relevant issues. For plugins with a frontend/backend pair, confirm deployment order and API compatibility. For community plugins, verify maintainers remain active and the new release supports your organization's Backstage version.

If alpha/beta APIs are used, inspect API diffs and prepare integration code updates if necessary.

### 9.3. Step 3 — Bump Backstage Packages and Plugins

The Backstage CLI provides a command to bump `@backstage` packages in the monorepo:

~~~sh
yarn backstage-cli versions:bump
~~~

This updates Backstage packages to the default `main` release line, keeping their dependency relationships aligned. You can target a specific release:

~~~sh
yarn backstage-cli versions:bump --release 1.57.0
~~~

Or track the `next` release line:

~~~sh
yarn backstage-cli versions:bump --release next
~~~

For plugins outside the `@backstage` scope, use `--pattern` to widen the bump scope:

~~~sh
yarn backstage-cli versions:bump --pattern '@{backstage,roadiehq}/*'
~~~

Do not use `next` in production unless your organization accepts preview/breaking-change risks. When using the Backstage Yarn plugin, you can use the `backstage:^` version range so package versions resolve from `backstage.json`; ensure `backstage.json` is available in CI and container builds.

### 9.4. Step 4 — Use Upgrade Helper and Codemods

After bumping packages:

1. Diff `backstage.json` before and after the upgrade.
2. Read the Backstage release and plugin changelogs.
3. Use the Backstage Upgrade Helper to review changes between the two releases.
4. Run any codemods provided by the release.
5. Check changes from the `create-app` template if applicable.
6. Update configuration, backend module registrations, and frontend extensions per migration guides.

The `create-app` template does not automatically update previously scaffolded app/backend structures. Read the `@backstage/create-app` changelog during upgrades and apply relevant template updates manually.

### 9.5. Step 5 — Test

| Layer | Example checks |
| --- | --- |
| Install/build | Package resolution, TypeScript compilation, frontend/backend builds |
| Unit | Components, API clients, transformers, permission logic |
| Integration | Backend calling upstream APIs, auth flows, database, and proxy |
| Contract | Frontend calling right backend APIs, compatible response schemas |
| End-to-end | Users opening entity pages and completing core flows |
| Security | Token scopes, authorization, secret redaction, and dependency scans |
| Upgrade regression | Legacy configs, Catalog metadata, TechDocs links, and custom extensions |

Do not check only whether the portal boots. Exercise the business workflows the plugin was installed to support.

### 9.6. Step 6 — Deploy to Staging and Production

Recommended rollout order:

1. Deploy the backend package/module before or at the same time as the matching frontend package.
2. Check health endpoints and post-deploy logs.
3. Test with a canary user cohort or subset of entities.
4. Monitor error rates, latency, auth failures, and rendered data.
5. Expand rollout once acceptance criteria are met.
6. Update the inventory and notify business owners.

For plugins with database migrations or backward-incompatible config changes, prepare dedicated data migration and rollback plans.

### 9.7. Step 7 — Rollback

Rollback must be prepared before deploying: keep previous artifacts/container images, lockfiles, and pre-upgrade config commits; identify compatible frontend/backend version pairs; prepare migration rollbacks if reversible; and define rollout stop thresholds.

Do not roll back only the frontend when a new backend changed APIs incompatibly unless you verified the backend supports both versions. For irreversible schema or data changes, prepare a forward-fix or backup-restore plan.

## 10. Handling Support Requests

### 10.1. Collecting Initial Context

Every issue report should include plugin ID/package name, Backstage release, frontend/backend plugin versions, Node.js/package manager versions, affected environment, start time and recent changes, reproduction steps, logs scrubbed of tokens/passwords/personal data/secrets, and test results from staging or the nearest version.

Never post kubeconfigs, OAuth tokens, private keys, or sensitive payloads in public GitHub issues.

### 10.2. Layered Triage

1. **Portal runtime:** check backend/frontend deployments, networking, databases, and proxies.
2. **Plugin integration:** check package versions, config, feature registrations, and permissions.
3. **Source system:** check APIs, rate limits, credentials, networking, and schemas from external systems.
4. **Plugin code:** build a minimal reproduction on a supported version.
5. **Upstream:** if the bug is in plugin code, search existing issues or open an issue/PR per repository guidelines.

Backstage core policy recommends reproducing bugs on the latest release. For community or vendor plugins, follow the specific repository/vendor support policy; do not assume all share the same policy.

### 10.3. Escalation

| Severity | Example | Handling |
| --- | --- | --- |
| P1 — portal-wide impact | Backstage fails to boot; multiple core plugins down | Platform incident process, rollback, or workaround |
| P2 — critical capability impact | Kubernetes/SCM integration broken for multiple teams | Internal owner triage; escalate upstream/vendor once reproduced |
| P3 — localized bug | One search result type or filter broken | File issue, apply workaround, schedule in fix cycle |
| P4 — enhancement | UI polish, metadata, or new feature | Product backlog and periodic review |

Severity levels and response targets are examples. Organizations must define their own severity tiers, business impact criteria, on-call rotations, and internal SLAs.

## 11. Plugin Security and Supply Chain

Plugins execute code in the frontend or backend and access APIs of other systems. Thus, plugins are part of the developer portal's attack surface.

Before installing or upgrading:

- Verify repository, maintainers, and package publisher.
- Inspect licenses and the dependency tree.
- Scan for CVEs and malicious packages per organizational supply chain procedures.
- Review OAuth, API token, and service account permissions requested by the plugin.
- Grant least-privilege permissions to backend identities.
- Never put secrets in frontend bundles, Catalog annotations, or URLs.
- Inspect how the plugin logs requests/responses and handles data.
- Verify authorization is enforced in the backend or source system; hiding UI is not access control.
- Monitor security advisories from upstream and vendors.

When a vulnerability is discovered, Security assesses severity/scope, the internal plugin owner identifies affected packages/versions/environments, Platform verifies patches and compatibility, and then executes an emergency upgrade or applies mitigations (narrowing privileges, blocking endpoints, or applying a forked patch). Finally, verify the fix in production and archive remediation evidence.

Do not wait for a routine upgrade cycle if a high-risk vulnerability affects live environments. Specific remediation SLAs must follow organizational security policy.

## 12. Deprecation, Replacement, and End-of-Support

A plugin may need to be retired when upstream is archived, maintainers stop responding, dependencies become incompatible, security risks emerge, or capabilities are superseded by another plugin.

Deprecation process:

1. **Proposal:** document rationale, risks, and replacement options.
2. **Impact analysis:** identify dependent pages, entity extensions, backend routes, templates, permissions, and users.
3. **Owner approval:** Platform and service owners approve the transition plan.
4. **Migration:** migrate data/configuration and test the replacement plugin.
5. **Communication:** announce end-of-support dates, behavior changes, and migration guides.
6. **Disable:** turn off the plugin in staging first, then roll out to production.
7. **Remove:** remove unused packages, configs, secrets, proxy routes, and resources.
8. **Archive:** retain migration guides, issue history, final version, and deprecation rationale.

If a plugin is forked internally, document who owns the fork, how upstream updates are synced, security patch responsibility, and exit conditions for retiring the fork. An unowned fork without a release process quickly becomes an unmanageable internal dependency.

## 13. Operations Example: Tech Radar Plugin

DEVOPS_BACKSTAGE wants to install `@backstage-community/plugin-tech-radar` to visualize technologies adopted across the organization.

Ownership workflow:

1. **Platform Engineering** receives the request and vets the plugin, repository, license, maintainers, release history, and compatibility.
2. **Developer Experience** assumes internal ownership of radar configuration, data, and user experience.
3. **Upstream community maintainers** serve as the contact for bugs in plugin code via community processes; they do not operate the internal portal.
4. **Security** reviews data sources, access permissions, and dependencies.
5. **Platform Engineering** installs the frontend package, configures routes/extensions, builds, and deploys.
6. **Developer Experience** validates radar data, quadrants/rings, and user flows.
7. Each upgrade cycle, the internal owner checks changelogs/compatibility, Platform runs CI/staging, and Security reviews advisories.

If the plugin loses upstream maintainers, the organization can choose to step up as maintainer via community governance, maintain a fork, or switch to another plugin. That decision must be reflected in the inventory and support tier.

## 14. Lab Exercise

**Scenario:** DEVOPS_BACKSTAGE has 35 frontend/backend plugins. Some belong to Backstage core, some are in Community Plugins, three are internally developed, and two are vendor-supplied under support contracts. Recently, a CI/CD plugin stopped publishing releases, and another plugin introduced a breaking change in its backend API.

**Requirements:**

1. Classify each plugin by origin: core, community, vendor, or internal.
2. Identify the upstream maintainer, internal technical owner, and business owner.
3. Create a plugin inventory with package/version, repository, support tier, compatibility, and last verified date.
4. Build a RACI matrix for support, upgrades, security, and deprecation.
5. Define three internal support tiers and response targets.
6. Read the Backstage Release & Versioning Policy and identify version skew constraints.
7. Plan a frontend/backend pair upgrade with safe deployment ordering.
8. Run `yarn backstage-cli versions:bump` and Upgrade Helper on a test branch.
9. Design CI checks for build, unit, integration, E2E, and security scans.
10. Create an issue triage template with redacted logs and reproduction steps.
11. Draft a response plan for the unmaintained CI/CD plugin: upstream contribution, fork, or replacement.
12. Write a deprecation notice and migration checklist for service owners.

**Completion criteria:** Every production plugin has one internal accountable owner; support channels and upstream maintainers are identified; current/target versions are recorded; frontend/backend pairs comply with the release policy; processes exist for testing, rollout, rollback, and deprecation.

## 15. Pre-Production Checklist

- [ ] Identified plugin origin and source repository.
- [ ] Located upstream maintainer or support channel.
- [ ] Assigned internal technical owner and business owner.
- [ ] Established RACI for operations, issues, upgrades, and security.
- [ ] Plugin inventory tracks packages, versions, compatibility, and last verified dates.
- [ ] License, dependencies, and security policy reviewed.
- [ ] Support tiers and response targets defined internally.
- [ ] Changelogs and peer dependencies checked.
- [ ] Backstage App Core and Plugin Core comply with the version skew policy.
- [ ] Frontend/backend plugin pairs have compatible versions and proper deployment order.
- [ ] Alpha/beta APIs identified and risks accepted.
- [ ] CI checks builds, tests, contracts, and security.
- [ ] Staging/canary, monitoring, and rollback plans are ready.
- [ ] Secrets and permissions enforce least privilege.
- [ ] Escalation process to upstream/vendor exists.
- [ ] Plan exists to assume ownership or replace if a plugin becomes unmaintained.
- [ ] Deprecations include migration guides and owner notifications.

## 16. Key Takeaways

Plugin ownership has three layers: **upstream maintainers** own the source code and plugin releases; **internal plugin owners** own integration, testing, compatibility, and upgrades within the enterprise Backstage instance; and **Platform Engineering** owns portal operations. Service owners validate data and business behavior, while Security governs risk. Community Plugin Maintainers review PRs, answer issues, and keep plugins updated within the community repository, but that does not create an SLA for adopters. Record owners and support tiers explicitly in your inventory, follow the version skew policy, test frontend/backend pairs, deploy the backend before or alongside the frontend, and keep rollbacks ready. When a plugin is no longer maintained, make an explicit decision to adopt ownership, fork, or replace it alongside a controlled deprecation plan.

## References

- [Backstage — Technical FAQ: Who Maintains Backstage?](https://backstage.io/docs/faq/technical/)
- [Backstage — Release & Versioning Policy](https://backstage.io/docs/overview/versioning-policy/)
- [Backstage — Keeping Backstage Updated](https://backstage.io/docs/getting-started/keeping-backstage-updated/)
- [Backstage — Configuring App with Plugins](https://backstage.io/docs/getting-started/configure-app-with-plugins/)
- [Backstage — Frontend Plugins](https://backstage.io/docs/frontend-system/architecture/plugins/)
- [Backstage Community — Governance](https://github.com/backstage/community/blob/main/GOVERNANCE.md)
- [Backstage Community Plugins — Repository and Workflow](https://github.com/backstage/community-plugins)
- [Backstage Community Plugins — Contributing Guide](https://github.com/backstage/community-plugins/blob/main/CONTRIBUTING.md)
- [Backstage — Plugin Directory](https://backstage.io/plugins/)
