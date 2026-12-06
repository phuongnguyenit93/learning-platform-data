# Finding Official or Community Plugins by Use Case

> **Chapter: Plugin Ecosystem.** In **DEVOPS_BACKSTAGE**, plugins bring developer tools, CI/CD, observability, security, and governance into a unified portal experience. The ecosystem includes plugins maintained by the Backstage project, plugins in Community Plugins, packages published by vendors or individuals, and organization-internal plugins. Each source has different release practices, support levels, and maintenance responsibilities. This lesson guides you through starting from real needs, finding candidates, evaluating fit, installing, and managing the plugin lifecycle.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish core plugins, community plugins, third-party plugins, and internal plugins.
2. Search for plugins in the Backstage Plugin Directory, the Community Plugins repository, and package registries.
3. Translate developer needs into plugin selection criteria.
4. Evaluate functionality, maintenance activity, licensing, security, and compatibility.
5. Check whether a plugin supports the old/new frontend system and the old/new backend system.
6. Distinguish frontend plugins, backend plugins, backend modules, and shared packages.
7. Install plugins into the right workspace of a Backstage monorepo.
8. Safely configure plugins, provider credentials, and entity integration.
9. Test a plugin in an isolated environment before rollout.
10. Manage plugin inventory, upgrades, replacements, and removal in a controlled manner.

## 2. Backstage Plugin Ecosystem Map

A plugin is a packaged unit of functionality that extends Backstage. A plugin can add pages, navigation items, entity cards, APIs, backend routes, or integrations with external systems. Some capabilities require both frontend and backend; others only require one side.

### 2.1 Core Plugins Maintained by the Backstage Project

Core plugins live in the main `backstage/backstage` repository and are typically published under the `@backstage/plugin-*` scope.

Examples:

| Need | Common core plugin/feature |
|---|---|
| Managing software entities | `@backstage/plugin-catalog` |
| Creating services from templates | `@backstage/plugin-scaffolder` |
| Technical documentation | `@backstage/plugin-techdocs` |
| Portal search | `@backstage/plugin-search` |
| Displaying Kubernetes resources | `@backstage/plugin-kubernetes` |
| Managing API definitions | `@backstage/plugin-api-docs` |

Core plugins are a natural starting point for foundational capabilities. However, you still need to verify the actual version, configuration, and feature set before integrating.

### 2.2 Community Plugins

Community Plugins is a separate repository where community members collaboratively develop, maintain, and release plugins. Plugins are grouped by workspace/topic, such as GitHub, Azure DevOps, Kubernetes, TechDocs, and many other integrations.

Packages usually use the `@backstage-community/plugin-*` scope, though you should verify the package repository and README to confirm their actual origin. Community Plugins uses Changesets for contributions and releases; workspaces can be released independently.

A plugin in Community Plugins does not automatically have the same maturity level, support level, or release schedule as a core plugin. Review the compatibility matrix and the specific plugin's README.

### 2.3 Third-Party Plugins

A third-party plugin is published by a company, tool vendor, or individual outside the core repository and Community Plugins. You can find them in the Plugin Directory or package registries.

This source can provide specialized integrations, but support responsibility generally belongs to the author or vendor. Check the license, repository, release history, issue responsiveness, package ownership, and security report handling before using one.

### 2.4 Internal Plugins

Internal plugins are developed in-house by the organization, typically located within the Backstage app's workspace or a dedicated company repository.

Examples:

- A page displaying internal compliance status.
- An entity card connecting to an internal CMDB or ticketing system.
- A backend plugin exchanging Backstage identity for internal credentials.
- A Scaffolder module providing actions aligned with company platform standards.

Internal plugins are appropriate when no external plugin meets the requirements or when logic is tightly coupled to proprietary systems. In return, the organization must own maintenance, testing, security, and upgrades.

### 2.5 Distinguishing Release Sources and Trust Levels

| Source | Characteristics | How to evaluate |
|---|---|---|
| Core Backstage | Maintained within the Backstage project | Check official documentation, release notes, and compatibility |
| Community Plugins | Co-developed by the community with a shared release process | Check workspace README, maintainers, compatibility matrix, and issues |
| Third-party | Self-published by a vendor or individual | Vet publisher, source, license, security, and support contract |
| Internal | Owned by the organization | Check internal owner, maintenance SLA, tests, and release process |

The package name or listing in the directory is only an initial indicator. Do not treat an npm scope, download count, or directory listing as sufficient proof of quality or security.

## 3. Starting from the Use Case

Do not begin by browsing a long list of plugins and trying to find places to install them. Clearly write down the job the developer needs to get done, the data to display, and the actions the portal needs to support.

### 3.1 Turning Needs into Concrete Requirements

A well-defined requirement answers:

- **User:** Developer, service owner, SRE, security engineer, or platform administrator?
- **Timing:** Do they need this information when creating a service, reviewing code, deploying, or handling an incident?
- **Target entity:** Component, API, Resource, System, Team, or the whole portal?
- **Data source:** Git provider, CI, Kubernetes, cloud, observability, security scanner, or internal system?
- **Actions:** Read-only, create, retry, approve, deploy, or modify configuration?
- **Permissions:** Who can view and who can act?
- **Outcome:** Reduce tab switching, increase self-service, or improve ownership?

For example, the request "we need a Kubernetes plugin" is too broad. A more concrete requirement is: "Service owners need to view Deployments, Pods, rollout status, and logs for workloads associated with a Component in the Catalog; operations are read-only; cluster access must go through the backend using a namespace-scoped service account."

### 3.2 Use-Case and Plugin Group Matrix

| Use case | Plugin group to look for | Questions to verify |
|---|---|---|
| Service and owner discovery | Catalog, catalog entity providers | Where are entities imported from? Which metadata is synchronized? |
| Creating new services | Scaffolder, template actions | Does it support SCM, secrets, approvals, and custom actions? |
| Viewing documentation | TechDocs, documentation integrations | Where do build/publish run? Which storage backends are supported? |
| Tracking builds | CI/CD | Does it display runs, logs, retries, and multiple pipelines? |
| Tracking deployments | Kubernetes, GitOps, deployment | Does it distinguish desired state from runtime health? |
| System observability | Monitoring, tracing, logging | Does it link entities to dashboard/service identifiers? |
| Security management | Vulnerability, code quality, policy | What data is displayed? Can access be scoped per entity? |
| Cloud management | Cloud inventory, cost, infrastructure | Does it support multiple accounts/projects across environments? |
| Search and discovery | Search, discovery | How are index sources, permission filtering, and ranking configured? |
| Organizational governance | Identity, RBAC, announcements | Is it compatible with existing identity providers and policies? |

### 3.3 Determining Whether You Need a Plugin or Built-in Configuration

Before searching for a new package, check what is already available in core Backstage or installed plugins. Sometimes a requirement only needs:

- Adding an annotation to an entity.
- Enabling an existing extension.
- Configuring a proxy or integration.
- Adding a Scaffolder action module.
- Adjusting a permission policy.
- Creating a link to the source system instead of embedding an entire UI.

Not every link to an external tool requires a new plugin. If you only need to open an existing dashboard, an entity link may suffice. If you need to read data, map entities, filter by permissions, or perform actions, a plugin may be a better fit.

## 4. Finding Plugins from Trusted Sources

### 4.1 Backstage Plugin Directory

Open the [Backstage Plugin Directory](https://backstage.io/plugins/) and search by category or tool name. The directory groups plugins into areas such as Catalog, CI/CD, Infrastructure, Monitoring, Discovery, Security, and API Management.

The directory classifies plugins into groups such as Core Features, Active Plugins, and Inactive Plugins. According to the directory description, Inactive plugins are packages with no NPM updates for over 365 days; they are kept for reference and may not work with newer Backstage versions.

The directory also notes that contributed open-source plugins have not been thoroughly vetted by the Backstage core team. Therefore, appearing in the directory only makes a plugin a candidate for evaluation, not an automatic recommendation to install.

### 4.2 Community Plugins Repository

Use [Backstage Community Plugins](https://github.com/backstage/community-plugins) to find community-maintained plugins.

Process:

1. Find the workspace by topic or provider.
2. Open the README of the specific plugin package.
3. Identify the frontend package, backend package, and accompanying modules.
4. Read the installation, configuration, permissions, and limitations sections.
5. Open the compatibility documentation.
6. Check issues, pull requests, releases, and maintainers.
7. Record the version and inspection date in your selection decision.

A workspace README may cover multiple packages. Do not install a backend package or module based solely on a similar name; verify the exact role of each package.

### 4.3 Checking the Compatibility Matrix

Community Plugins publishes support tables for:

- Backstage version compatibility.
- New Frontend System support.
- New Backend System support.

The New Frontend System table shows whether a package supports the new frontend system, which Backstage version was tested, and whether the export is under the `/alpha` subpath.

The compatibility table is a point-in-time snapshot. It does not replace checking `peerDependencies`, the README, changelog, and testing a build in your organization's own repository.

### 4.4 Checking Package Registries and Repositories

Once you find a package, cross-check:

- Exact package name and npm scope.
- Repository URL in package metadata.
- Latest version and release history.
- `peerDependencies` and `dependencies`.
- Declared license.
- Maintainers and publisher.
- Release notes, deprecations, and security advisories.
- Whether the README provides clear installation instructions.

If a package points to a nonexistent repository, closed source, or an unidentifiable publisher, clarify this before introducing it into a portal with access to internal systems.

## 5. Evaluating Plugin Quality Before Selection

A suitable plugin must satisfy the use case, be compatible with your Backstage architecture, and be maintainable by the organization over the long term.

### 5.1 Functionality and Fit

Compare requirements against actual capabilities:

- Does the plugin provide the exact entity card, page, API, or action needed?
- Does it support the entity kinds and annotations currently used in the Catalog?
- Does it support multiple organizations, projects, clusters, or instances?
- Does it filter by namespace, owner, environment, or branch?
- Does it perform write/state-changing operations?
- Are there critical limitations or missing features?

Read the README and inspect demos or source code. Do not infer features from the package name or screenshots.

### 5.2 Maintenance Activity

Check the following signals:

| Signal | What to look for? |
|---|---|
| Releases | Are there recent releases? Are there changelogs and migration notes? |
| Issues | Are critical bugs acknowledged and addressed? |
| Pull requests | Are PRs reviewed, tested, and regularly merged? |
| Maintainers | Is there a clear maintainer or responsible organization? |
| CI | Are there build/test/lint workflows for the package? |
| Deprecation | Are there warnings that the package or API is about to be removed? |

Do not rely on the latest commit date alone to judge quality. A stable plugin may change infrequently; conversely, frequent commits do not guarantee safe releases.

### 5.3 Technical Compatibility

Check four compatibility areas:

1. Backstage app version and framework APIs.
2. Frontend system: old, new, or both.
3. Backend system: old, new, or both.
4. Node.js, React, TypeScript, package manager, and repository peer dependencies.

Do not upgrade the entire app framework just to adopt a single plugin without evaluating migration costs. If a plugin only supports the old frontend, consider the conversion utility for legacy third-party plugins or choose another package. Compatibility wrappers are transitional solutions; verify behavior and test thoroughly before production.

### 5.4 Licensing and Software Supply Chain

Verify the licenses of the package and transitive dependencies against organizational policy. Do not assume every plugin in the same repository shares the same license if package metadata or notices state otherwise.

Check:

- License and distribution/notice obligations.
- Whether the package is published from a verified repository.
- Dependency tree and whether packages contain post-install scripts.
- Version pinning and lockfile practices.
- Dependency vulnerabilities/advisories.
- Security report intake process.
- Access permissions the plugin requires from external providers.

A plugin running in Backstage can read the Catalog, logs, tokens, or call backend APIs. Vet permissions and data flows proportionally to the sensitivity of the data.

### 5.5 Security and Permissions

Specifically check:

- Do tokens live in the browser or the backend?
- Does the plugin use user OAuth delegation or a shared service account?
- Do backend routes enforce authentication and authorization?
- Can entity annotations alter the target host or URL?
- Are there risks of SSRF, injection, open redirect, or secret exposure?
- Do logs record tokens, request bodies, or sensitive data?
- Does the plugin perform retry, deploy, delete, or approve actions?
- Is there a permission framework integration or policy hook to restrict actions?

If a plugin only hides action buttons on the frontend without enforcing checks on the backend, do not treat that as proper authorization.

### 5.6 Operational Cost

A plugin can increase:

- Frontend and backend build times.
- Bundle size and page load times.
- API requests to providers and rate limit consumption.
- Number of credentials/service accounts to manage.
- Database, cache, and storage requirements.
- Complexity during Backstage upgrades.
- On-call load when integrations fail.

Prefer plugins that solve a clear need and have an accountable owner. Avoid installing multiple plugins that display the same data source with no one maintaining them.

## 6. Evaluation Scorecard and Selection Decision

You can use the following scorecard to compare two or more candidates. Scores are an internal evaluation method, not a Backstage certification.

| Criterion | Suggested weight | Question |
|---|---:|---|
| Functional fit | 25% | Does it adequately solve the mandatory use cases? |
| Compatibility | 20% | Does it match the current Backstage/frontend/backend versions? |
| Maintenance | 15% | Are there owners, releases, and issue handling? |
| Security | 15% | Are credentials, permissions, and data flows safe? |
| License/supply chain | 10% | Are the license and dependencies acceptable? |
| Documentation/testing | 10% | Are README, setup, tests, and troubleshooting sufficient? |
| Operational cost | 5% | Can it be operated and upgraded within current capacity? |

Suggested scoring scale:

- 0: Does not meet requirements or no evidence.
- 1: Minimal fit; high risk.
- 2: Partially meets requirements; significant workarounds needed.
- 3: Meets core use cases; acceptable limitations remain.
- 4: Good fit; relatively complete documentation and evidence.
- 5: Full fit; tested in a production-like environment.

Mandatory requirements such as unacceptable licenses, framework incompatibility, or unresolved security risks are hard blockers. Do not use a high total score to offset a critical blocker.

### 6.1 Candidate Comparison Example

Suppose you need to display deployment and GitOps status for a Component:

| Candidate | Good fit when | What to check |
|---|---|---|
| Core Kubernetes plugin | You need to view Kubernetes resources linked to an entity | Cluster access, entity annotations, RBAC, and log exposure |
| Community Argo CD plugin | You need to view Application sync and health from Argo CD | Instance mapping, auth, permissions, and frontend compatibility |
| Internal deployment plugin | You need to unify multiple deploy systems or custom policies | Custom build cost, API contract, owner, and test coverage |

Do not conclude which plugin is best by name alone. Select a candidate after cross-checking actual systems, data, permissions, and Backstage versions.

## 7. Understanding Package Structure Before Installing

An integration may be published across multiple packages. The Backstage architecture describes how a plugin can typically consist of a frontend plugin, frontend module, backend plugin, backend module, and isomorphic packages.

| Package type | Role | Typical install location |
|---|---|---|
| Frontend plugin | Pages, tabs, cards, navigation, and UI | `packages/app` |
| Frontend module | Extends another frontend plugin | `packages/app` |
| Backend plugin | API routes and server-side processing | `packages/backend` |
| Backend module | Adds capabilities via a backend plugin's extension point | Same backend instance as the extended plugin |
| Isomorphic/shared package | Shared types, schemas, or logic | Dependency of packages that use it |

A backend module typically extends a target plugin via an extension point and must be deployed alongside that plugin in the same backend instance. It is not a standalone backend service.

### 7.1 Frontend Plugins Do Not Equal Backend Plugins

A frontend plugin can call:

- A Backstage backend API.
- The Backstage proxy.
- External APIs with appropriate CORS and authentication.
- Custom backend plugins built by the organization.

If the plugin README requires a backend package or module, installing only the frontend package is not enough. Conversely, a backend package will not automatically surface UI if the frontend package has not been installed and wired into the app.

## 8. Installing Plugins into a Backstage App

A Backstage app is typically a Yarn workspace monorepo with entry point packages `packages/app` and `packages/backend`.

### 8.1 Installing a Frontend Plugin

Example of installing the Tech Radar community plugin:

```bash
yarn --cwd packages/app add @backstage-community/plugin-tech-radar
```

Frontend plugins are added to the app package's dependencies, not the root `package.json`. Check the README to see whether you need to configure additional extensions, routes, APIs, or entity cards.

### 8.2 Feature Discovery in the New Frontend System

The new frontend system supports automatically discovering frontend plugins from the app package's dependencies. Common configuration:

```yaml
app:
  packages: all
```

With feature discovery, plugins installed in the app package can be automatically discovered and added to the app. You can use include/exclude filters to restrict which packages are discovered.

Feature discovery requires the app to be built with the Backstage CLI, which is the default setup for new Backstage apps. If a plugin does not appear, check whether the package is excluded and whether feature discovery is enabled in the app.

### 8.3 Manual Installation in the New Frontend System

If you want to control ordering or the app does not have feature discovery enabled, import the plugin export and pass it into `createApp`:

```tsx
import { createApp } from '@backstage/frontend-defaults';
import techRadarPlugin from
  '@backstage-community/plugin-tech-radar/alpha';

const app = createApp({
  features: [
    techRadarPlugin,
  ],
});

export default app.createRoot();
```

Some plugins only export new frontend system support under the `/alpha` subpath. Only use exports published in the README and compatibility matrix for that package version.

### 8.4 Installing in the Old Frontend System

The old frontend system typically requires importing plugins or extensions and attaching them to routes or entity pages in `App.tsx` or `EntityPage.tsx`. Attachment depends on the plugin:

- Page plugins may need a route and navigation item.
- Entity plugins may need a card or tab in EntityPage.
- Plugins providing APIs may need API registration in the app.
- Plugins with frontend modules may need extensions added to the plugin they extend.

Do not copy new frontend examples into an old frontend app or vice versa. Read the exact section of documentation matching your app system.

Plugins are part of the built application bundle. Backstage does not dynamically download and install arbitrary plugins at runtime simply by adding a configuration line; to use a new plugin, you must add the package to the app/backend, configure, build, and redeploy according to your organization's release process.

## 9. Installing Backend Plugins and Modules

Backend plugins are added to the backend package:

```bash
yarn --cwd packages/backend add @backstage/plugin-kubernetes-backend
```

With the new backend system, register the plugin or module in the backend entry point:

```ts
backend.add(
  import('@backstage/plugin-kubernetes-backend'),
);
```

If a plugin has separate modules, install the module per the README and register it in the same backend instance. A module extends a target plugin; ensure the target plugin is already installed and initialized.

Example registration structure:

```ts
backend.add(
  import('@backstage/plugin-catalog-backend'),
);
backend.add(
  import('@backstage/plugin-catalog-backend-module-github'),
);
```

This illustrates the relationship between a plugin and a module. Actual module names, dependencies, and configuration must be taken from the respective package README.

With the old backend system, plugins can be initialized and mounted via routers according to legacy instructions. Do not mix registration styles of the two backend systems in the same setup.

## 10. Configuring and Integrating Plugins

Installing the package is only the first step. A plugin typically requires configuring providers, annotations, credentials, routes, or permissions.

### 10.1 Reading the Plugin's Own Configuration

Check the README and source configuration schema to determine:

- Which keys go into `app-config.yaml`.
- Which keys require environment variables or a secret store.
- Whether multiple provider instances are supported.
- Which annotations are needed on entities.
- Whether there is a backend URL or proxy endpoint.
- Whether there are feature flags or extension settings.
- Whether there is a dedicated permission policy.

Do not invent config key names by guessing. Use the exact schema for the installed package version.

### 10.2 Binding Plugins to Entities

Many plugins use entity annotations to locate repositories, clusters, dashboards, projects, or service identifiers.

Annotations such as those pointing to a Grafana dashboard or CI repository must be read from the plugin README. Annotations are reference metadata; they do not replace provider credentials or authorization.

If an annotation can contain a URL/host controlled by entity authors, check whether the plugin enforces an allowlist or validation. The backend should not send credentials to arbitrary hosts taken from metadata.

### 10.3 Managing Secrets and Identity

- Store API tokens and OAuth Client Secrets in a secret store or environment variables.
- Never put secrets in Catalog descriptors, template outputs, or public frontend config.
- Use a dedicated service account per integration.
- Grant least-privilege permissions scoped by repository/project/namespace.
- Prefer short-lived tokens or workload identity if supported by the provider.
- Maintain a process for rotating and revoking credentials.
- Never log Authorization headers, private keys, or raw secrets.

### 10.4 Separating Permissions by Function

Distinguish read permissions from write permissions:

- Reading dashboards or build status may require only read-only credentials.
- Retrying builds, deploying, approving, or deleting requires dedicated permissions.
- Enforce authorization in the backend/provider, not merely by hiding UI buttons.
- Identify what data may appear in logs and who can read them.
- Record audit logs for state-changing operations.

## 11. Testing Plugins Before Rollout

Do not deploy directly to production just because a package installs cleanly. Test in a development or staging environment with representative data.

### 11.1 Build and Runtime Checks

1. Install the package at a compatible version.
2. Run package manager install and verify dependency resolution.
3. Build frontend and backend.
4. Run type checking and linting using repository scripts.
5. Start the app and backend.
6. Verify routes, extensions, entity cards, or backend endpoints.
7. Inspect startup logs and requests to providers.
8. Verify the plugin does not break existing routes or extensions.

### 11.2 Testing Use Cases and Permissions

Use a test entity with production-like metadata:

- Entity with valid annotations.
- Entity missing annotations.
- Provider unavailable.
- Expired or under-privileged credentials.
- Authorized reader vs. unauthorized user.
- Denied write operation.
- Provider API rate limited or timed out.
- Large datasets, many entities, or multiple provider instances.

Ensure provider failures do not render the entire Catalog or entity page unusable.

### 11.3 Controlled Rollout

- Enable the plugin for a pilot group or a subset of entities first.
- Monitor frontend errors, backend logs, and provider API quotas.
- Evaluate page load times and data freshness.
- Verify permission policies and auditing.
- Prepare a way to disable extensions or roll back package versions.
- Expand only after the plugin owner and integration team confirm results.

## 12. Managing the Plugin Lifecycle

Every plugin needs a clear owner and rationale. Maintain an inventory:

| Inventory field | Contents |
|---|---|
| Plugin/package | Name and version currently in use |
| Use case | Job the plugin solves |
| Source | Core, Community, third-party, or internal |
| Owner | Responsible team |
| Frontend/backend support | Systems and packages used |
| Provider/credentials | External system and credential reference |
| Permission/data | Permissions and types of data the plugin accesses |
| License | License and compliance notes |
| Compatibility | Tested Backstage version |
| Upgrade path | Target version, migration, and rollback |
| Status | Proposed, trial, active, deprecated, or removed |

### 12.1 Upgrading

Before upgrading:

1. Read release notes for both the plugin and Backstage.
2. Check peer dependencies and the compatibility matrix.
3. Read breaking changes and migration guides.
4. Update packages and lockfile on a separate branch.
5. Build and test frontend/backend.
6. Verify configuration and permissions.
7. Test in staging against a real or sandbox provider.
8. Roll out and monitor logs.

Do not mass-upgrade plugins just because new versions exist. Prioritize security fixes, compatibility, and bugs affecting actual use cases.

### 12.2 Replacing or Removing Plugins

Before removing:

- Identify pages, extensions, APIs, and backend routes currently in use.
- Locate entity annotations and configuration dedicated to that plugin.
- Identify dependent template actions or modules.
- Check links from other plugins or custom code.
- Plan replacement data/features if needed.
- Remove frontend packages, backend packages/modules, and corresponding configuration.
- Rebuild/retest the app and verify routes/permissions.
- Clean up credentials after confirming no consumers remain.

Removing packages while leaving behind config or entity annotations creates dead metadata and confuses maintainers.

## 13. Common Errors and Troubleshooting

| Symptom | Possible cause | How to resolve |
|---|---|---|
| Plugin not found in directory | Search term differs from category or plugin is unlisted | Search Community Plugins and package registries; verify repository |
| Plugin is in directory but does not work | Inactive or incompatible package | Check inactive status, releases, and compatibility |
| Package installed but page does not appear | Feature discovery not enabled or extension/route not mounted | Check `app.packages`, include/exclude, and frontend wiring |
| Plugin only shows an empty UI | Backend package/module not installed or provider config missing | Check README and backend logs |
| Build fails on peer dependency | Incompatible Backstage/plugin versions | Check peerDependencies and compatibility matrix |
| New frontend does not pick up old plugin | No export supporting new frontend system | Check for alpha export or compatibility wrapper |
| Backend module fails to start | Target plugin not installed or module in wrong backend instance | Register plugin and module in the same backend |
| Provider returns 401/403 | Expired credentials or missing scope/permission | Check service account, token, and provider policy |
| Plugin cannot find entity | Incorrect annotation key or entity not refreshed | Cross-check README and Catalog metadata |
| Plugin slows down entity page | Too many requests, large payloads, or slow provider API | Check network, caching, pagination, and lazy loading |
| Plugin leaks out-of-scope data | Backend does not filter by caller or credentials are overly broad | Fix authorization and narrow credentials |
| Upgrade causes runtime error | Breaking change or missed migration | Read changelog, roll back, and upgrade step by step |
| Package of unclear origin | Repository/publisher metadata mismatch | Halt installation; verify publisher and source |
| Abandoned plugin | No maintainer or no releases for a long time | Fork with an owner, replace, or remove from inventory |

## 14. Lab Exercise: Selecting a Plugin for a Deployment Use Case

### Scenario

A Platform team wants to display deployment status for Components in DEVOPS_BACKSTAGE. They use Kubernetes and Argo CD. Developers need to view workload health, sync status, and links to source systems. Deployment execution permissions remain governed by pipeline/Argo CD policies.

### Part A — Write Requirements

1. Identify target entities as Component and Resource in the Catalog.
2. List required display data: cluster, namespace, workload, sync status, health status, and timestamp.
3. Define who can view logs or resource details.
4. Decide whether the portal is read-only or needs write actions.
5. Verify whether provider APIs are reachable from the Backstage backend.

### Part B — Find Candidates

1. Inspect the core Kubernetes plugin.
2. Search for Argo CD plugins in the Plugin Directory and Community Plugins.
3. Open each package's README.
4. Check frontend/backend packages and annotations.
5. Read the compatibility matrix for the current Backstage version.
6. Check releases, issues, license, and security model.

### Part C — Compare and Decide

| Criterion | Kubernetes plugin | Argo CD plugin |
|---|---|---|
| Data source | Kubernetes API | Argo CD API |
| Primary status | Workload/runtime resources | GitOps application sync/health |
| Mapping | Entity metadata and Kubernetes annotations/labels | Application identifier/annotation per plugin |
| Permissions | Kubernetes RBAC/service account | Argo CD account/token and policy |
| Question answered | How is the workload running? | Is the desired state synced and healthy? |

Both can be installed if they provide complementary information. Do not treat them as complete drop-in replacements for each other.

### Part D — Test

1. Install plugins on a test branch.
2. Configure read-only credentials.
3. Link a test Component to a Kubernetes workload and an Argo CD application.
4. Check the entity card and detail page.
5. Test an entity missing annotations.
6. Test provider unavailability and expired credentials.
7. Verify unauthorized users cannot read sensitive data.
8. Verify links open the correct cluster/application in the source system.

### Part E — Rollout Decision

Document the selected plugins, rationale, limitations, owner, versions, permissions, credential references, and upgrade plan. Expand only after displayed data is verified accurate and the Platform team accepts operational ownership of the integration.

### Completion Criteria

- Translate use cases into concrete requirements.
- Distinguish core, community, third-party, and internal plugins.
- Know how to search for plugins in the Plugin Directory and Community Plugins.
- Check compatibility matrices and package dependencies.
- Evaluate maintenance, licensing, security, and permissions.
- Select the right frontend/backend packages.
- Install plugins into the right workspace and frontend/backend system.
- Test in an isolated environment before rollout.
- Maintain inventory, ownership, and an upgrade path.
- Have clear decisions when a plugin is no longer maintained.

### Self-Check Questions

1. How do Core plugins differ from Community Plugins in terms of maintenance source?
2. Why is appearing in the Plugin Directory not sufficient to decide to install a plugin?
3. What indicator does the Directory use to mark a plugin as Inactive?
4. What does the Community Plugins compatibility matrix help verify?
5. Which workspaces are frontend plugins and backend plugins installed into?
6. How does a backend module differ from a backend plugin?
7. When does feature discovery automatically detect a plugin?
8. When do you need manual installation or a compatibility wrapper?
9. Why do peerDependencies and the Backstage version matter?
10. Why must licenses and the dependency tree be vetted?
11. Why is hiding buttons on the frontend insufficient to protect write operations?
12. What should be recorded in the plugin inventory before rollout?

## 15. References

- [Backstage Plugin Directory](https://backstage.io/plugins/)
- [Backstage — Configuring App with Plugins](https://backstage.io/docs/getting-started/configure-app-with-plugins/)
- [Backstage — Installing Plugins](https://backstage.io/docs/frontend-system/building-apps/installing-plugins/)
- [Backstage — Frontend Plugin Architecture](https://backstage.io/docs/frontend-system/architecture/plugins/)
- [Backstage — Architecture Overview](https://backstage.io/docs/overview/architecture-overview/)
- [Backstage — New Backend System](https://backstage.io/docs/backend-system/)
- [Backstage — Technical FAQ: Plugin Installation Model](https://backstage.io/docs/faq/technical/)
- [Backstage — Converting Third-party Plugins from the Old System](https://backstage.io/docs/frontend-system/building-apps/plugin-conversion/)
- [Backstage Community Plugins Repository](https://github.com/backstage/community-plugins)
- [Community Plugins — Compatibility Documentation](https://github.com/backstage/community-plugins/tree/main/docs/compatibility)
- [Community Plugins — Contributing Guide](https://github.com/backstage/community-plugins/blob/main/CONTRIBUTING.md)

> **Version Note:** The Plugin Directory, Community Plugins compatibility matrix, package READMEs, and peer dependencies are updated independently. Re-verify them at installation time and pin tested versions in the lockfile. Scorecard numbers are internal evaluation suggestions. This lesson focuses on finding and selecting plugins; a dedicated technical Content QA pass has not yet been performed.
