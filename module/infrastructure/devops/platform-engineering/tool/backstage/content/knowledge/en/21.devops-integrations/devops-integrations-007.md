# Integrating Quality, Security, or Cost Management When Needed

## Learning Objectives

After completing this lesson from the **DevOps Integrations** chapter of **DEVOPS_BACKSTAGE**, you will be able to:

1. Identify the specific problem to solve before selecting a code quality, security, or FinOps plugin.
2. Distinguish Backstage core capabilities from third-party plugins and organization-built integrations.
3. Select plugins based on data source, version compatibility, frontend/backend model, and maintenance health.
4. Link SonarQube results to Components in the Software Catalog.
5. Display GitHub code scanning and Dependabot alerts using Security Insights.
6. Bring billing data into Cost Insights via `CostInsightsApi`.
7. Manage credentials, access permissions, annotations, and per-environment configuration.
8. Test the accuracy, freshness, and traceability of data displayed in Backstage.
9. Establish an operational workflow so integration results lead to concrete remediation actions.

## 1. Why Doesn't Every Component Need Every Integration?

Backstage is a developer portal capable of connecting many tools across the DevOps toolchain. However, an entity page should only display information that helps users make decisions. If every Component has dozens of tabs and widgets, developers struggle to tell what needs attention first.

Before adding an integration, define the question the team needs answered:

- **Code quality:** Does the Component have quality defects, technical debt, or a failing quality gate?
- **Security:** Does the repository have vulnerabilities, code scanning alerts, or dependency alerts that require action?
- **Cost:** Which team is incurring cloud costs, where is spend rising, and what changes can reduce costs?

Each question requires an authoritative data source, a way to map that data to a Catalog entity, and an owner responsible for acting on the findings.

For example, in the Payments system:

- SonarQube supplies code quality metrics for the `payments-api` repository.
- GitHub Security/Dependabot supplies security alerts for the repository.
- The billing system supplies costs by team, project, or resource; Cost Insights presents those figures tied to Catalog entities.

These integrations surface data inside the developer portal. They do not replace the underlying scanners, billing platforms, policy engines, or remediation workflows in the source systems.

## 2. Selecting the Right Integration Type

You can start from three categories of needs:

| Need | Data to inspect | Example tools/plugins | Typical display location |
| --- | --- | --- | --- |
| Quality | Bugs, vulnerabilities, code smells, coverage, technical debt, quality gate | SonarQube / SonarCloud | Entity card or Code Quality tab |
| Security | Code scanning alerts, dependency vulnerabilities, severity, resolution status | GitHub Security Insights, Dependabot, Snyk, Dependency-Track | Security tab or entity overview |
| Cost | Daily spend, trends, team/service allocation, anomalies, savings opportunities | Cost Insights and billing data client | Cost Insights page, team view, or entity card depending on plugin |

Do not pick a plugin merely because of a familiar product name. Verify:

1. Does the plugin pull data from the exact product and edition your organization runs?
2. Does the plugin support your current Backstage version and frontend system?
3. Does the plugin require a frontend package, backend package, or both?
4. Is data fetched with a backend service token or the signed-in user's identity?
5. Does the plugin require specific annotations or metadata on Catalog entities?
6. Is data updated on a schedule, on page load, or via webhooks?
7. Is the plugin actively maintained with upgrade guidance?
8. Can it be tested and supported if the upstream data source goes down?

The Backstage Plugin Directory groups solutions under Code Quality, Security, and FinOps. The community plugin ecosystem is broad, but not every plugin is vetted by core Backstage maintainers. Review the README, changelog, package metadata, issues, and license before adopting one in production.

## 3. General Integration Architecture

An integration typically consists of four parts: data source, authentication mechanism, Catalog entity mapping, and UI presentation.

~~~mermaid
flowchart LR
    SRC["DevOps Tool<br/>Quality / Security / Billing"] --> AUTH["API or connector<br/>Token / OAuth / Service identity"]
    AUTH --> MAP["Catalog entity mapping<br/>Annotation / Repo URL / Owner"]
    MAP --> API["Backend or frontend API client"]
    API --> UI["Entity card / Tab / Dashboard"]
    UI --> ACT["Owner acts on finding<br/>Remediation / Optimization"]
    CAT["Software Catalog"] --> MAP
~~~

| Element | Question to answer |
| --- | --- |
| Data source | Which system is the source of truth for the metrics? |
| Credentials | Does the token belong to a service account or the end user? |
| Entity mapping | Which Component, API, or System corresponds to the tool's data? |
| Frontend | Where do results appear and who is allowed to see them? |
| Ownership | Who is responsible for resolving findings or cost anomalies? |
| Freshness | When was the data last updated and where is the timestamp displayed? |

### 3.1. Using the Catalog Entity as the Anchor

The Software Catalog provides stable identifiers for Components, APIs, Systems, Resources, Groups, and Users. Integrations should use metadata or annotations to bind tool data to entities.

Example Component:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  namespace: default
  title: Payments API
  description: API for payment transaction processing
  annotations:
    github.com/project-slug: acme/payments-api
    sonarqube.org/project-key: payments-platform/payments-api
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  system: system:default/payments-platform
~~~

Each annotation must follow the plugin's exact contract. Do not guess annotation names because plugins only read the specific keys they were built to support.

### 3.2. Frontend and Backend Have Distinct Responsibilities

Frontend plugins render cards, tabs, pages, or dashboards. Backend plugins can hold credentials, call tool APIs, and normalize data. Some integrations use the user's OAuth/SCM auth directly from the frontend; others use backend service credentials.

Never pass backend tokens into Catalog annotations, query strings, frontend bundles, or source code. Annotations should only hold non-sensitive identifiers such as project keys, repository slugs, or resource IDs.

## 4. Integrating Code Quality with SonarQube

SonarQube and SonarCloud analyze source code and report metrics such as bugs, vulnerabilities, code smells, coverage, and technical debt. The Backstage SonarQube plugin displays code statistics for the project linked to a Component.

In the current community plugin, common packages are:

- `@backstage-community/plugin-sonarqube`: frontend UI.
- `@backstage-community/plugin-sonarqube-react`: helpers and entity predicates.
- `@backstage-community/plugin-sonarqube-backend`: backend API integration.

This is a community plugin. Verify package versions and compatibility guidance against your app's Backstage release.

### 4.1. Installing Frontend Packages

From the Backstage root directory:

~~~bash
yarn --cwd packages/app add @backstage-community/plugin-sonarqube @backstage-community/plugin-sonarqube-react
~~~

The plugin provides `EntitySonarQubeCard` for Component pages. Example with a legacy `EntityPage`:

~~~tsx
import { EntitySonarQubeCard } from '@backstage-community/plugin-sonarqube';
import { isSonarQubeAvailable } from '@backstage-community/plugin-sonarqube-react';
import { EntitySwitch } from '@backstage/plugin-catalog-react';

const overviewContent = (
  <Grid container spacing={3} alignItems="stretch">
    <Grid item md={6}>
      <EntityAboutCard variant="gridItem" />
    </Grid>
    <EntitySwitch>
      <EntitySwitch.Case if={isSonarQubeAvailable}>
        <Grid item md={6}>
          <EntitySonarQubeCard variant="gridItem" />
        </Grid>
      </EntitySwitch.Case>
    </EntitySwitch>
  </Grid>
);
~~~

`EntitySwitch` renders the card only when the entity has the data/annotation the plugin requires. This prevents Components not analyzed by SonarQube from displaying an empty card.

### 4.2. Installing and Registering the Backend Module

~~~bash
yarn --cwd packages/backend add @backstage-community/plugin-sonarqube-backend
~~~

With the new backend system:

~~~ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage-community/plugin-sonarqube-backend'));

backend.start();
~~~

If your backend still uses the legacy system, follow the backend instructions for your exact package version. Do not mix new backend module registration with legacy plugin setup.

### 4.3. Configuring SonarQube Instances

Example single-instance configuration:

~~~yaml
sonarqube:
  baseUrl: https://sonarqube.example.internal
  apiKey: ${SONARQUBE_API_KEY}
  authType: Bearer
~~~

The backend module supports `Basic` or `Bearer` `authType`; plugin docs note `Basic` is the default, so explicitly set `Bearer` if your instance's token requires it.

Tokens should be stored in a secret manager or backend environment variables. Never put API keys in `catalog-info.yaml` or frontend config.

For multiple instances, you can configure a named `instances` list:

~~~yaml
sonarqube:
  instances:
    - name: default
      baseUrl: https://sonarqube.example.internal
      apiKey: ${SONARQUBE_DEFAULT_TOKEN}
      authType: Bearer
    - name: cloud
      baseUrl: https://sonarcloud.io
      apiKey: ${SONARCLOUD_TOKEN}
      authType: Bearer
~~~

The instance name in the annotation selects the corresponding configuration.

### 4.4. Linking a Component with a Project Key

Add the annotation to the repository's `catalog-info.yaml`:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  annotations:
    sonarqube.org/project-key: payments-api
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
~~~

The value must be the SonarQube/SonarCloud project key, not the project's display name.

When using multiple instances:

~~~yaml
metadata:
  annotations:
    sonarqube.org/project-key: cloud/payments-api
~~~

In this example, `cloud` is the instance name and `payments-api` is the project key. The instance prefix can be omitted to use the default instance.

### 4.5. Interpreting Metrics in Context

The SonarQube card displays quality metrics and technical debt. Technical debt is shown as a duration; if your instance uses a non-default number of working hours per day, align display configuration so numbers match SonarQube.

Never interpret a single metric as a complete measure of software quality. High coverage does not guarantee bug-free code, and low code smells do not prove a system meets operational requirements.

A failing quality gate should prompt inspecting details in SonarQube and creating remediation work with an owner, deadline, and priority.

## 5. Integrating Security Findings with Security Insights

Roadie's Security Insights brings GitHub security findings onto the Component page, including code scanning alerts and Dependabot alerts. The plugin provides alert tables, search/filtering, severity levels, and links back to GitHub for detailed triage.

Current package in Roadie's documentation:

~~~bash
yarn --cwd packages/app add @roadiehq/backstage-plugin-security-insights
~~~

This plugin relies on GitHub sign-in and Backstage SCM auth to fetch data using the user's session.

### 5.1. Configuring SCM Authentication

In app APIs:

~~~ts
import { ScmAuth } from '@backstage/integration-react';

export const apis = [
  // Existing app API factories
  ScmAuth.createDefaultApiFactory(),
];
~~~

The app must enable the GitHub auth provider and allow users to sign in with an identity authorized to view the repository's security alerts.

### 5.2. Adding Security Insights and Dependabot Tabs

With a legacy `EntityPage`, add the plugin content inside `EntityLayout`:

~~~tsx
import {
  EntitySecurityInsightsContent,
  EntityGithubDependabotContent,
  isSecurityInsightsAvailable,
} from '@roadiehq/backstage-plugin-security-insights';

<EntityLayout.Route
  path="/security-insights"
  title="Security Insights"
  if={isSecurityInsightsAvailable}
>
  <EntitySecurityInsightsContent />
</EntityLayout.Route>

<EntityLayout.Route
  path="/dependabot"
  title="Dependabot"
  if={isSecurityInsightsAvailable}
>
  <EntityGithubDependabotContent />
</EntityLayout.Route>
~~~

The `isSecurityInsightsAvailable` guard hides the tabs if the entity lacks repository information. The plugin uses the repository location from the entity; entities ingested from GitHub usually carry the Catalog-generated managed-by location annotation.

### 5.3. Data Prerequisites and Licensing

Security Insights calls the GitHub Security API. Code scanning requires GitHub Advanced Security to be enabled on the repository. Per plugin documentation, code scanning on private repositories requires an appropriate Advanced Security license; do not assume installing the Backstage plugin alone provides all data.

If an organization only wants to display Dependabot alerts, verify that Dependabot is configured and authorized separately. Tabs can be enabled or hidden based on organizational needs and GitHub organization capabilities.

### 5.4. Distinguishing Service Tokens from User Tokens

Security Insights uses the user's GitHub sign-in. This differs from the SonarQube backend model that uses a service account API key.

The advantage is that data is fetched according to the logged-in user's permissions. The trade-off is that users need corresponding GitHub access and two users may see different data.

Do not swap this model for a shared admin token if the plugin was not designed for it. Using an overly broad token could expose security findings to users who are not authorized to view them directly on GitHub.

### 5.5. Other Security Options

Depending on your tooling, the Plugin Directory also lists integrations such as Snyk, Dependency-Track, Sysdig, Wiz, or Advanced Cluster Security. Pick one source aligned with your existing AppSec workflow and avoid dumping findings from multiple scanners into one view without distinguishing source, status, and priority.

A single vulnerability can appear across a dependency scanner, container scanner, and code scanner. Preserve finding IDs and source links so owners know where to remediate and avoid double counting.

## 6. Integrating Cost Visibility with Cost Insights

Cost Insights helps developers view cloud spending in the context of teams and Catalog entities, track trends, compare spend against business metrics, and receive cost-saving recommendations.

Current package in Backstage Community Plugins:

~~~bash
yarn --cwd packages/app add @backstage-community/plugin-cost-insights
~~~

Unlike SonarQube and Security Insights, Cost Insights requires your organization to supply data through a client implementing the `CostInsightsApi` interface. Installing the frontend package alone does not automatically connect AWS, Azure, GCP, or any billing system.

### 6.1. Cost Data Architecture

~~~mermaid
flowchart LR
    BILL["Cloud billing exports<br/>AWS / Azure / GCP"] --> ETL["ETL / Cost allocation"]
    ETL --> MAP["Map project/resource<br/>to Catalog Group or Entity"]
    MAP --> CLIENT["CostInsightsApi client"]
    CLIENT --> CI["Cost Insights UI"]
    CI --> TEAM["Team reviews trends and action items"]
~~~

Billing data can be exported from cloud providers, aggregated in a data warehouse, or supplied by a FinOps platform. The Cost Insights client transforms that data into the model expected by the UI.

### 6.2. Creating a `CostInsightsApi` Client

The plugin README requires creating a client implementing `CostInsightsApi`. You can start with a mock client example to stand up the UI, then replace it with an adapter reading real billing data.

~~~ts
import { CostInsightsApi } from '@backstage-community/plugin-cost-insights';

export class CompanyCostInsightsClient implements CostInsightsApi {
  // Implement the required methods per the interface
  // of the installed plugin version.
  // Fetch data from your billing API or data warehouse.
}
~~~

Do not guess method names from an older README version. Inspect the type definitions of the installed package to implement the exact current interface.

Register the client using an API factory:

~~~ts
import { createApiFactory } from '@backstage/core-plugin-api';
import { costInsightsApiRef } from '@backstage-community/plugin-cost-insights';
import { CompanyCostInsightsClient } from './CostInsightsClient';

export const apis = [
  createApiFactory({
    api: costInsightsApiRef,
    deps: {},
    factory: () => new CompanyCostInsightsClient(),
  }),
];
~~~

In a production client, scope data by Group/owner and time window, normalize currencies, handle missing data gracefully, and never return one team's spend to unauthorized viewers.

### 6.3. Configuring Cost Insights

Example:

~~~yaml
costInsights:
  engineerCost: 180000
  products:
    compute:
      name: Compute
    database:
      name: Database
    storage:
      name: Storage
  metrics:
    dailyActiveUsers:
      name: Daily active users
      default: true
    transactions:
      name: Transactions
~~~

`engineerCost` is required according to the current README and represents the average annual cost of an engineer, including benefits per your organization's data conventions.

`products` and `metrics` are optional. Product keys use camelCase; each product requires a display name. Metrics allow comparing costs against business metrics such as daily active users or transaction volume.

Never use the sample `engineerCost` number as real financial data. Finance/FinOps must agree on currency, timeframe, overhead, and allocation rules before publishing numbers.

### 6.4. Displaying the Cost Insights Page

In the new frontend system, the plugin provides page and nav extensions; if feature discovery is enabled, the package can be discovered automatically per app configuration.

In legacy apps, add `CostInsightsPage` to routes:

~~~tsx
import { CostInsightsPage } from '@backstage-community/plugin-cost-insights';

<FlatRoutes>
  {/* Existing routes */}
  <Route
    path="/cost-insights"
    element={<CostInsightsPage />}
  />
</FlatRoutes>
~~~

Add the route to navigation matching your current sidebar structure. For the new frontend system, inspect the plugin's extensions rather than adding legacy routes into a new app.

### 6.5. Action Items and Cost Alerts

`CostInsightsApi` can return alerts or recommendations via `getAlerts`. You can use built-in alerts or write custom alerts enforcing company policies, such as:

- Project costs spiking compared to the prior 30 days.
- Resources lacking an owner or cost center.
- Usage rising without a corresponding increase in business metrics.
- A migration offering potential cost savings.
- Billing data with incomplete tagging.

Alerts should include timeframe, source, responsible team, and suggested action. Avoid drawing cost-cutting conclusions before understanding root causes and impacts on reliability or performance.

## 7. Installing Plugins According to Backstage's Frontend System

Backstage currently has the new frontend system alongside legacy apps. Plugin installation depends on which system your app uses.

### 7.1. New Frontend System

Typically, frontend plugins are added to `packages/app` dependencies. If the app enables feature discovery via:

~~~yaml
app:
  packages: all
~~~

compatible plugins are discovered and installed automatically. Some third-party plugins do not yet support the new frontend system; check compatibility guides or conversion utilities before using them.

### 7.2. Legacy Frontend System

Legacy apps typically require:

- Adding the package to `packages/app`.
- Importing the plugin/API factory.
- Adding components to `EntityPage` or routes.
- Updating sidebar navigation if the plugin adds a standalone page.
- Verifying routes and cards do not collide with other extensions.

Do not mix `app.extensions` syntax from the new frontend system with `EntityLayout.Route` from legacy apps in the same configuration.

### 7.3. Backend Plugins

If a plugin includes a backend package, add it to `packages/backend` and register the module according to your current backend system. Check the package's README because not every plugin needs a dedicated backend.

Values such as API keys, internal base URLs, client credentials, and service account tokens must live in backend config/secret stores. The frontend should receive only data the backend authorizes it to return.

## 8. Linking Data to the Software Catalog

A useful integration must answer: "Which Component does this data belong to?" Without mapping, developers have to locate projects in the source tool and cross-reference the Catalog manually.

### 8.1. Using Annotations When Required by Plugins

Example:

~~~yaml
metadata:
  annotations:
    sonarqube.org/project-key: payments-platform/payments-api
    github.com/project-slug: acme/payments-api
~~~

Project keys and repository slugs are non-secret identifiers. Never store tokens or passwords in annotations.

### 8.2. Using Entity Relations and Owners

Catalog entities carry `owner`, `system`, `domain`, and relations. Cost or quality data can be aggregated along these dimensions if your adapter maintains proper mappings.

For example:

- SonarQube project keys map to Components.
- GitHub repositories map to Components via source location or `project-slug` annotation.
- Cost centers or cloud projects map to Groups/Systems/Components via a mapping table in the FinOps client.

Do not guess owners from repository names when they are available in the Catalog. The Catalog manages ownership; external tools manage findings and metrics.

### 8.3. Handling Unmapped Components

If a plugin cannot find a project key or repository:

- Display a clear missing-annotation/mapping state.
- Guide the owner to add the identifier.
- Never attach data from a similarly named project by guessing.
- Track the rate of unlinked Components to improve onboarding.

An incorrect mapping is worse than a missing mapping because it can display another service's vulnerabilities or costs.

## 9. Managing Credentials and Access Control

Quality, security, and cost integrations often expose sensitive internal data. Design access controls from the outset.

### 9.1. Least-Privilege Credentials

| Integration | Typical credential | Principle |
| --- | --- | --- |
| SonarQube backend | Service account API token | Read-only access to required project metrics |
| Security Insights | User's GitHub OAuth/SCM auth | Data follows the signed-in user's GitHub permissions |
| Cost Insights | Backend billing adapter/API credential | Read only authorized cost data; scope by team/cost center |

Never use a broad admin token when a plugin only needs read access. Never put credentials into frontend bundles, `catalog-info.yaml`, Scaffolder outputs, or logs.

### 9.2. Do Not Rely on Hiding Tabs to Secure Data

Hiding an entity tab is purely a UI behavior. If the backend endpoint still serves data to any caller, the data remains directly accessible.

Verify:

- Is the backend endpoint authenticated?
- Is there an appropriate permission policy or authorization check?
- Does the client filter data by user/group?
- Could a service token read data broader than the user's own permissions?
- Do search indexes or caches store sensitive content?
- Do error messages leak tokens or URLs containing credentials?

### 9.3. Cost Data Requires Dedicated Authorization

Cloud spending is often financially and strategically sensitive. You may restrict Group owners to their own team's spend while allowing Platform/FinOps to view organization-wide data.

The `CostInsightsApi` client should enforce access control on the backend/data source when accessed through a server. If the client calls an API from the frontend, verify the upstream API enforces authorization for the current user.

## 10. Turning Integration Findings into Actionable Workflows

A widget that merely displays numbers does not improve software quality on its own. Connect findings to owners and workflows.

| Finding | Suggested action | Owner |
| --- | --- | --- |
| SonarQube quality gate failure | Open project report, create remediation issue, track quality gate | Component owner |
| Critical code scanning alert | Triage finding, assess exploitability, and ship security fix | Service owner / AppSec |
| Pending Dependabot update | Review dependency update and run tests | Repository owner |
| Abnormal cost spike | Inspect resources, traffic, and billing labels | Service owner / FinOps |
| Cost allocation missing owner | Add tags/cost center and Catalog mapping | Platform / Finance |
| Stale or out-of-sync data | Check connector, token, and ingestion schedule | Integration owner |

If Scaffolder actions or an issue-management plugin are available, you can launch remediation tasks from findings. Always enforce permissions and confirmation before automating edits to repositories, dependencies, or infrastructure.

## 11. Testing Integrations Before Production

### 11.1. Connectivity Testing

- Backend reaches the source host.
- TLS certificates are valid.
- Token holds required read scopes.
- API responses match expected schemas.
- Rate limits and timeouts are handled cleanly.
- Logs do not contain tokens or sensitive data.

### 11.2. Entity Mapping Testing

Create a sandbox Component with a known project key/repository mapping. Compare data shown in Backstage against the source tool.

Test edge cases as well:

- Missing annotation.
- Nonexistent project key.
- Archived repository.
- Component transferred to a new owner.
- Two entities accidentally sharing the same identifier.
- Entity in a non-default namespace.

### 11.3. Permission Testing

Test with at least two identities:

- A user authorized to view the project/findings/cost center.
- A user unauthorized to view that data.

Verify both API and UI enforce permissions. Never test solely with an administrator account.

### 11.4. Data Freshness Testing

Display timestamps or last-updated times if supported by the plugin. Compare against when data was updated in the source tool.

If data is cached, document cache TTL and refresh mechanisms. For Cost Insights, clarify whether a billing period is finalized or still estimated.

### 11.5. Failure and Resilience Testing

Test these scenarios:

- Expired token.
- Source API returning 429 or 5xx.
- Deleted or renamed project key.
- Delayed billing export.
- Backend plugin restart.
- Frontend failing to load a card.
- Missing Catalog mapping.

The integration should display clear error states and links to the source system when possible. Never allow an outage in one external tool to break the entire Catalog page.

## 12. Operations and Measuring Effectiveness

Track each integration with appropriate metrics:

| Category | Operational metrics |
| --- | --- |
| Quality | Percentage of Components with SonarQube mapping, quality gate status, last analysis timestamp |
| Security | Findings by severity, finding age, remediation rate, repositories missing scanning |
| Cost | Daily/monthly spend, allocation coverage, untagged spend, anomaly count |
| Connector | API latency, error rate, token expiry, rate limits, cache age |
| Catalog mapping | Entities missing annotations, broken mappings, unresolved owners |

Do not make raw alert counts the sole goal. A team discovering more findings may simply be improving scanner coverage. Also track time to remediate, severity distribution, finding age, and false-positive rates.

### 12.1. Data Freshness

Integration usefulness depends on data freshness:

- SonarQube metrics change after a new analysis run.
- Security alerts change when GitHub scans or dependency updates complete.
- Cost data can lag due to billing/export cycles.
- Catalog mappings update when entity metadata is revised.

If a widget displays older figures, clearly indicate the last updated timestamp so developers do not mistake stale data for current state.

### 12.2. Upgrading Plugins

Before upgrading:

1. Review release notes and peer dependencies.
2. Verify compatibility with your Backstage version.
3. Check frontend system support.
4. Inspect API, annotation, and config schema changes.
5. Run build/typecheck and integration tests.
6. Validate in staging.
7. Maintain a rollback plan in case a plugin breaks `EntityPage` or backend startup.

Community plugins may change package names, APIs, or maintenance status. Record an internal owner responsible for tracking dependencies.

## 13. Troubleshooting

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| SonarQube card missing | Missing `project-key` annotation or frontend plugin not installed | Check annotation and `EntitySwitch` predicate |
| SonarQube returns 401/403 | Wrong API key or missing read permissions | Check backend secret, `authType`, and service account |
| SonarQube cannot find project | Project name used instead of project key | Copy project key from SonarQube project settings |
| Wrong SonarQube instance | Missing or wrong instance prefix in annotation | Match instance name against config |
| Security Insights tab empty | Entity cannot map to GitHub repo or user not signed in | Check source location, GitHub auth, and repo permissions |
| No code scanning alerts visible | GitHub Advanced Security disabled or lacking permissions/license | Check repository security settings |
| Dependabot shows no data | No alerts exist or missing permission to read dependency alerts | Check GitHub repository and user permissions |
| Cost Insights fails to open | Missing `CostInsightsApi` client or route/extension unregistered | Check API factory and frontend setup |
| Cost Insights reports missing `engineerCost` | Required config omitted | Add `engineerCost` per Finance conventions |
| Cost data mismatches team | Billing project mapped to wrong Catalog Group/Entity | Check mapping table and owner |
| Stale cost data | Billing export or ETL incomplete | Check ingestion timestamp and update schedule |
| Plugin incompatible with frontend | Package does not support current frontend system | Follow compatibility guide or choose another plugin |
| Backend fails to start | Bad module/package/config | Check dependencies, backend registration, and config schema |
| One user sees data another cannot | Integration uses user-scoped auth or differing policies | Check identities and permissions at the source |
| Catalog page loads slowly | Plugin makes synchronous API calls or lacks caching | Check latency, timeouts, and backend cache |

### 13.1. Distinguishing Mapping Errors from Source Errors

If a card fails to appear, verify mapping first:

1. Does the entity have the required annotation or repository location?
2. Does the identifier match the exact project or repository?
3. Is the entity kind included in the card's predicate?
4. Are the backend and frontend plugins registered?

If mapping is correct, inspect credentials, endpoints, API quotas, and logs. Do not repeatedly rotate tokens when the real cause is a wrong project key.

### 13.2. Handling Source Outages

External plugins must never render the Catalog unusable. Use timeouts, caching, or graceful error states. If a card cannot load, show a helpful message and a link to the source system when possible.

For security and cost data, never present stale numbers as freshly updated. Surface timestamps or a stale indicator so owners know to verify.

## 14. Hands-On Exercise for DEVOPS_BACKSTAGE

The Platform team wants to add three data views to Component `payments-api`:

- Code quality from SonarQube.
- Vulnerabilities from GitHub Security/Dependabot.
- Cloud costs for the Payments team.

Design and implement a test integration:

1. Select a plugin for each need and verify packages are actively maintained.
2. Install SonarQube frontend/backend packages and configure a staging instance.
3. Add `sonarqube.org/project-key` to the Component descriptor.
4. Install Security Insights and enable GitHub SCM auth.
5. Verify the repository has code scanning/Dependabot data and the user has read permission.
6. Build a `CostInsightsApi` client using mock billing data.
7. Configure `engineerCost`, `products`, and `metrics`.
8. Wire the appropriate cards, tabs, and pages for your current frontend system.
9. Test two Components: one with valid mappings and one missing mappings.
10. Test using both an authorized user and an unauthorized user.
11. Cross-check Backstage figures against the source systems.
12. Add timestamps and error handling when sources are unreachable.
13. Define owners and next steps for a failing quality gate, critical vulnerability, and cost anomaly.

**Reference hints:**

- The SonarQube project key is an identifier, not the project display name.
- Security Insights relies on GitHub sign-in/SCM auth and the user's permissions.
- GitHub code scanning depends on Advanced Security and repository settings.
- Cost Insights requires a `CostInsightsApi` client; the plugin does not automatically ingest cloud billing sources.
- Catalog owners identify remediation teams; they do not replace authorization in source tools.
- Test with staging/mock data before using production tokens.

## 15. Production Checklist

- [ ] Clear business question defined for every integration.
- [ ] Selected plugins are compatible with your Backstage version and frontend system.
- [ ] Licenses, changelogs, dependencies, and maintenance status reviewed.
- [ ] Internal owner assigned for plugins and connectors.
- [ ] Source-of-truth data system identified.
- [ ] Catalog annotations/identifiers map accurately to entities.
- [ ] Credentials have least-privilege access and are stored securely.
- [ ] Tokens are never placed in annotations, frontend bundles, or logs.
- [ ] Data visibility enforces user/group policies.
- [ ] Data has timestamps or clear freshness policies.
- [ ] Timeouts, caching, and source error handling implemented.
- [ ] Missing mappings display clearly rather than fuzzy-matching similar names.
- [ ] Tested with both authorized and unauthorized users.
- [ ] Metrics cross-checked against source tools.
- [ ] Findings and cost anomalies have assigned owners and follow-up actions.
- [ ] Upgrade and rollback procedures documented for plugins.
- [ ] External plugin failures cannot break the entire Catalog page.

## 16. Key Takeaways

- Integrate code quality, security, or cost tools only when there is a clear business question and actionable workflow.
- The Plugin Directory helps explore options, but you must evaluate maintenance, licensing, security, and compatibility.
- The SonarQube plugin links Components via `sonarqube.org/project-key` and can use a backend API key.
- Security Insights displays GitHub code scanning/Dependabot findings using the signed-in user's SCM auth.
- Code scanning requires GitHub Advanced Security to be enabled along with appropriate permissions.
- Cost Insights requires a `CostInsightsApi` client connected to billing data; `engineerCost` is a required setting.
- Annotations are identifiers, not secret storage.
- Catalog owners guide ownership and remediation routing, not runtime authorization.
- Enforce data access at the backend/API level rather than merely hiding frontend tabs.
- Continuously monitor mappings, data freshness, connector errors, and finding ownership.
- A good integration helps developers understand results and know what step to take next.

## References

1. [Backstage — Plugin Directory](https://backstage.io/plugins/) — explore plugins across Code Quality, Security, FinOps, and other categories; note that community plugins require independent evaluation.
2. [Backstage — Installing Plugins](https://backstage.io/docs/frontend-system/building-apps/installing-plugins/) — installing frontend plugins and feature discovery.
3. [Backstage — Configuring App with Plugins](https://backstage.io/docs/getting-started/configure-app-with-plugins/) — adding plugins, verifying feature discovery, and configuring extensions.
4. [Backstage Community — SonarQube Plugin](https://github.com/backstage/community-plugins/tree/main/workspaces/sonarqube/plugins/sonarqube) — frontend package, `EntitySonarQubeCard`, and project key annotation.
5. [Backstage Community — SonarQube Backend](https://github.com/backstage/community-plugins/tree/main/workspaces/sonarqube/plugins/sonarqube-backend) — backend module, `baseUrl`, `apiKey`, `authType`, and multi-instance config.
6. [Backstage Well-known Annotations](https://backstage.io/docs/features/software-catalog/well-known-annotations/) — `sonarqube.org/project-key` annotation.
7. [Roadie — Security Insights Plugin](https://roadie.io/backstage/plugins/security-insights/) — GitHub code scanning, Dependabot, SCM auth, and entity page setup.
8. [Backstage Community — Cost Insights](https://github.com/backstage/community-plugins/tree/main/workspaces/cost-insights/plugins/cost-insights) — `CostInsightsApi` client, `engineerCost`, `products`, `metrics`, page, and alerts.
9. [Backstage Plugin Directory — Security and FinOps](https://backstage.io/plugins/) — additional security and cost options to evaluate by source system.
10. [GitHub — About code scanning](https://docs.github.com/en/code-security/code-scanning/introduction-to-code-scanning/about-code-scanning) — concepts and prerequisites for GitHub code scanning.
11. [GitHub — About Dependabot alerts](https://docs.github.com/en/code-security/dependabot/dependabot-alerts/about-dependabot-alerts) — dependency vulnerability alerts and remediation.
