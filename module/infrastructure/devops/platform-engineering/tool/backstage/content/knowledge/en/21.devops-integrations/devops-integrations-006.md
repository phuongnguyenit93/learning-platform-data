# Linking Monitoring Dashboards, Alerts, and Incident Runbooks

## Lesson Objectives

After completing this lesson, you will be able to:

- Explain how the Software Catalog serves as an entry point to each service's operational tools.
- Use `metadata.links` to link dashboards, alert consoles, incidents, and runbooks.
- Use `metadata.annotations` to connect entities with Grafana, PagerDuty, and DevOps plugins.
- Distinguish static tool links from cards rendering live dynamic data on an entity page.
- Configure the Grafana plugin to display dashboards and alerts relevant to a Component.
- Map a Component to a PagerDuty service to view on-call schedules and active incidents.
- Connect TechDocs runbooks to an entity and design a clear incident response path.
- Verify URLs, access permissions, credentials, and metadata in the DEVOPS_BACKSTAGE portal.

## 1. From Software Catalog to Service Operations Hub

When a service experiences an incident, developers often have to open multiple systems: dashboards to check metrics, an alert console to inspect firing alerts, PagerDuty to find who is on call, and a runbook to follow remediation steps. If each tool uses different naming or search conventions, responders waste valuable time locating the right resources.

The Software Catalog can serve as a shared starting point. Each Component in the Catalog stores service identification metadata and links to operational tools. Plugins can also read entity annotations to display live data directly on the entity details page.

For example, in DEVOPS_BACKSTAGE, the `orders-service` entity page can provide:

- Latency, throughput, error rate, and saturation dashboards in Grafana.
- Firing alerts or rule statuses related to the service.
- PagerDuty service details, current on-call responders, and open incidents.
- Runbooks for handling 5xx errors, database connection pool exhaustion, and deployment rollbacks in TechDocs.
- Links to deployment history, CI/CD pipelines, or log explorers.

The Catalog stores relatively stable metadata such as owners, service names, links, and integration identifiers. Dashboards, alert states, incidents, and deployments change continuously; specialized plugins or APIs remain the source of truth for current state. Do not use the Catalog to store telemetry or real-time copies of operational state.

## 2. Two Linking Mechanisms in Entity Metadata

Backstage provides two key metadata fields for connecting entities to external tools: `metadata.links` and `metadata.annotations`.

### 2.1. `metadata.links`: Navigation URLs for Users

`metadata.links` is a list of hyperlinks associated with an entity. Each link requires `url`; `title`, `icon`, and `type` are optional.

Example:

```yaml
metadata:
  links:
    - url: https://grafana.acme.example.com/d/orders-overview/orders-service
      title: Monitoring Dashboard
      icon: dashboard
      type: monitoring
    - url: https://alerts.acme.example.com/#/alerts?filter=service%3Dorders-service
      title: Orders Service Alerts
      icon: alert
      type: alerting
    - url: https://backstage.acme.example.com/docs/default/component/orders-service/
      title: Operational Runbooks
      icon: docs
      type: documentation
    - url: https://pagerduty.com/service-directory/P123456
      title: PagerDuty Service
      icon: alert
      type: incident-management
```

These links appear in the entity's Links section. Users still need permissions on the target system to view the content. Backstage only navigates to the URL; it does not grant access.

The `type` field is an organization-defined classification label; Backstage does not enforce a fixed list of types. You can standardize types such as `monitoring`, `alerting`, `incident-management`, `documentation`, and `deployment`.

The `icon` value is a semantic key. The app may need to map keys like `dashboard`, `alert`, `docs`, or `search` to icon components; if no mapping exists, Backstage may fall back to a default icon. If you are unsure which icons your app registers, omit `icon` and let the UI render its default symbol.

### 2.2. `metadata.annotations`: Identifiers for Plugin Integrations

`metadata.annotations` consists of string key/value pairs commonly used to reference external systems or supply data to plugins.

Example:

```yaml
metadata:
  annotations:
    grafana/dashboard-selector: orders-service
    grafana/alert-label-selector: service=orders-service
    pagerduty.com/service-id: P123456
    backstage.io/techdocs-ref: dir:.
```

Annotations do not generate UI or call APIs by themselves. The corresponding plugin must be installed and configured to read those annotations. The same key may carry plugin-specific semantics; always follow the documentation for your installed plugin version.

Never use the `backstage.io/` prefix for custom annotations. That prefix is reserved for Backstage core annotations. For internal keys, use an organization-owned domain or plugin namespace such as `acme.io/`.

### 2.3. When to Use `links` vs. `annotations`

| Need | Mechanism to use | Example |
| --- | --- | --- |
| Open a dashboard in Grafana | `metadata.links` | Full dashboard URL |
| Open Alertmanager or a log explorer | `metadata.links` | URL pre-filtered for the service |
| Open a TechDocs runbook | `metadata.links` and TechDocs annotation | Direct link to the doc page plus `backstage.io/techdocs-ref` |
| Plugin discovers dashboards by service | `metadata.annotations` | `grafana/dashboard-selector` |
| Plugin queries alerts by label | `metadata.annotations` | `grafana/alert-label-selector` |
| Map Component to a PagerDuty service | `metadata.annotations` | `pagerduty.com/service-id` |

Backstage recommends using well-known annotations when an annotation matches the integration purpose; `links` are best suited for supplementary navigation. Links do not trigger plugin behavior.

## 3. Linking Monitoring Dashboards and Alerts with Grafana

Grafana is a canonical example of service observability integration. The Backstage Community plugin can display a dashboard list, recent alerts, and an embedded overview dashboard on the entity page.

### 3.1. Grafana Plugin Components

The community plugin `@backstage-community/plugin-grafana` provides these primary components:

| Component | Function |
| --- | --- |
| `EntityGrafanaDashboardsCard` | Displays dashboards selected for the entity |
| `EntityGrafanaAlertsCard` | Displays alerts associated with the entity |
| `EntityOverviewDashboardViewer` | Embeds the overview dashboard declared on the entity |
| `DashboardViewer` | Embeds a specific dashboard |

Dashboard and alert cards let users see Component-relevant signals right on the entity page. Static dashboard URLs in `metadata.links` remain useful for jumping straight into Grafana or when the portal does not have the plugin installed.

### 3.2. Installing the Frontend Plugin

From the Backstage root directory:

```bash
yarn --cwd packages/app add @backstage-community/plugin-grafana
```

With the New Frontend System and feature discovery, the plugin can be discovered automatically. To enable it manually, add the feature according to your version's guide:

```tsx
import grafanaPlugin from '@backstage-community/plugin-grafana/alpha';

export const app = createApp({
  features: [
    // Other features
    grafanaPlugin,
  ],
});
```

If the app uses the Legacy Frontend System, imports and card wiring in `EntityPage.tsx` differ from the New Frontend System. Do not mix both styles in the same application.

### 3.3. Configuring Proxy and Credentials

The community plugin uses the Backstage proxy to call the Grafana API. Example for a single Grafana instance:

```yaml
proxy:
  '/grafana/api':
    target: https://grafana.acme.example.com/
    headers:
      Authorization: Bearer ${GRAFANA_TOKEN}

grafana:
  domain: https://grafana.acme.example.com
  unifiedAlerting: true
```

Store the token in your backend secret store or environment variables. Proxy configuration keeps the API token server-side; never place tokens in entity annotations, `catalog-info.yaml`, or frontend code.

The Grafana account used by the plugin should hold only the minimum read permissions required. Community plugin docs state that the `Viewer` role is sufficient for reading dashboards and alerts. If you need multiple Grafana instances, configure each host with its own proxy path and credentials, then select the instance on the entity.

### 3.4. Binding a Component to Dashboards and Alerts

Example `catalog-info.yaml` for Orders Service:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-service
  description: Backend service for processing orders.
  annotations:
    grafana/dashboard-selector: orders-service
    grafana/alert-label-selector: service=orders-service
spec:
  type: service
  lifecycle: production
  owner: group:default/team-orders
```

Meaning:

- `grafana/host-id` selects a Grafana instance declared in plugin configuration.
- `grafana/dashboard-selector` selects dashboards matching the service.
- `grafana/alert-label-selector` selects alerts by label in Grafana Unified Alerting.

For Grafana Legacy Alerting, alert linking may use dashboard tags instead of a label selector. Check your `unifiedAlerting` setting and exact plugin version docs before choosing annotations. Avoid mixing selector syntaxes across plugin generations.

If the plugin configures multiple hosts, the annotation value must match a configured instance ID. If no host annotation is set, the plugin falls back to its configured default host.

### 3.5. Embedding an Overview Dashboard

If you want a dashboard rendered directly inside the entity page, the community plugin provides `EntityOverviewDashboardViewer`. The dashboard URL is declared via annotation:

```yaml
metadata:
  annotations:
    grafana/overview-dashboard: https://grafana.acme.example.com/d/abc123/orders-overview?orgId=1&kiosk
```

This component embeds the dashboard via an `iframe`. Grafana must permit embedding and configure appropriate cookie settings; plugin docs note `allow_embedding=true` and `cookie_samesite=none` in `grafana.ini`. Because this impacts browser and cookie security, enable it only after reviewing Grafana security policies.

If embedded dashboards are unnecessary, using the dashboard list card or an external Grafana link is simpler and avoids `iframe` dependencies.

## 4. Linking Alerts and Incidents with PagerDuty

Grafana helps observe metrics and alert rules. PagerDuty adds the incident coordination perspective: which service is impacted, who is on call, which incidents are open, and what recent changes occurred.

### 4.1. What Does the PagerDuty Plugin Display?

The PagerDuty plugin for Backstage can display PagerDuty data tied to an entity:

- Current on-call responder or schedule.
- Active incidents.
- Recent service changes.
- Service dependencies.
- Ability to trigger/create an incident from Backstage when integration and permissions allow.

The plugin maps a PagerDuty service to a Backstage entity. When properly mapped, users do not need to search PagerDuty manually and cross-reference Component names.

### 4.2. Installing Frontend and Backend

Per PagerDuty's guide, install the packages:

```bash
yarn --cwd packages/app add @pagerduty/backstage-plugin
yarn --cwd packages/backend add @pagerduty/backstage-plugin-backend
```

With the New Backend System, add the backend plugin to your entry point:

```ts
backend.add(import('@pagerduty/backstage-plugin-backend'));
```

The frontend needs the PagerDuty card added to the entity page or the corresponding extension enabled per your plugin version. If using the Legacy Frontend System, follow the guide to wire `EntityPagerDutyCard` into `EntityPage.tsx`.

### 4.3. Mapping a Component via Service ID

In the Component's descriptor, add the annotation:

```yaml
metadata:
  annotations:
    pagerduty.com/service-id: P123456
```

`P123456` is only an illustrative ID; replace it with your organization's real PagerDuty service ID. You can use `pagerduty.com/account` when a single Backstage instance connects to multiple PagerDuty accounts.

When only `pagerduty.com/service-id` is declared, the PagerDuty card can display service information, but the Create Incident button remains disabled. Creating incidents requires appropriate integration configuration and the integration key annotation per plugin docs. Never place a real integration key directly into Catalog YAML if it is treated as a secret.

### 4.4. Entity Processor and Mapping Synchronization

PagerDuty provides an optional Entity Processor. This processor is recommended when you want to map services through the `/pagerduty` UI and synchronize service dependencies between PagerDuty and Backstage. These sync features are not fully available with just the frontend/backend plugins alone.

If your organization only needs to display data from Git-managed annotations, you can start with static mapping. If you need automated discovery and synchronization, evaluate the Entity Processor alongside API permissions and metadata update workflows.

## 5. Linking Alertmanager, Log Explorers, and Other Systems

Not every DevOps tool has a Backstage plugin compatible with your version or organizational requirements. In those cases, `metadata.links` offers a lightweight, clear integration option.

Example:

```yaml
metadata:
  links:
    - url: https://alertmanager.acme.example.com/#/alerts?filter=%7Bservice%3D%22orders-service%22%7D
      title: Alertmanager - Orders
      icon: alert
      type: alerting
    - url: https://logs.acme.example.com/explore?var-service=orders-service
      title: Log Explorer - Orders
      icon: search
      type: logging
    - url: https://traces.acme.example.com/services/orders-service
      title: Distributed Tracing
      icon: dashboard
      type: tracing
    - url: https://deploy.acme.example.com/apps/orders-service
      title: Deployment History
      icon: build
      type: deployment
```

Replace the example URLs with the actual endpoints and filter syntax of your organization's Alertmanager, log platform, tracing backend, or deployment tool.

Static links are appropriate when users simply need to launch the external UI. If you want live alert, log, or deployment status rendered directly on the entity page, you need a matching plugin or a custom frontend/backend plugin. Annotations can supply service IDs, clusters, namespaces, or selectors to a plugin, but integration code must exist to read those values.

## 6. Connecting Runbooks and Incident Guides with TechDocs

Dashboards show what is happening; alerts detect abnormal conditions; runbooks tell responders what to do next. Every production service therefore needs runbooks with a clear owner and update workflow.

### 6.1. Placing Runbooks in TechDocs

Store documentation in the service's repository, for example:

```text
orders-service/
├── catalog-info.yaml
├── mkdocs.yml
└── docs/
    ├── index.md
    └── runbooks/
        ├── high-error-rate.md
        ├── database-pool-exhausted.md
        └── rollback-deployment.md
```

In `catalog-info.yaml`, enable the TechDocs source:

```yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:.
```

When the descriptor, `mkdocs.yml`, and `docs` directory live in the same folder, `dir:.` is the right source reference. If docs live in a subdirectory or separate repository, choose the source reference matching your actual repository layout.

### 6.2. Linking Directly to Runbooks

Add links to the overview documentation or commonly used runbooks:

```yaml
metadata:
  links:
    - url: https://backstage.acme.example.com/docs/default/component/orders-service/
      title: TechDocs - Orders Service
      icon: docs
      type: documentation
    - url: https://backstage.acme.example.com/docs/default/component/orders-service/runbooks/high-error-rate
      title: Runbook - High Error Rate
      icon: docs
      type: runbook
    - url: https://backstage.acme.example.com/docs/default/component/orders-service/runbooks/rollback-deployment
      title: Runbook - Rollback Deployment
      icon: docs
      type: runbook
```

TechDocs page paths can vary by namespace, entity name, and frontend configuration. After publishing TechDocs, open the live page in the portal and copy the canonical URL into metadata rather than guessing the slug.

The `backstage.io/techdocs-ref` annotation tells TechDocs where the documentation source resides; it does not automatically create individual links for each runbook. `metadata.links` provides clear navigation shortcuts to critical runbooks.

### 6.3. Structuring Runbook Content Consistently

A useful runbook helps on-call responders act safely and quickly. It should include:

1. **Symptoms:** which alerts, dashboard signals, or log patterns lead to this runbook.
2. **Impact scope:** affected services, endpoints, dependencies, and user groups.
3. **Prerequisites:** required permissions, tools, change windows, and who to notify.
4. **Diagnosis:** metric/log/trace queries and how to identify root cause.
5. **Recovery:** step-by-step mitigation, rollback, or traffic shifting procedures.
6. **Verification:** which metrics and alerts must return to normal.
7. **Escalation:** owner, on-call rotation, and escalation criteria.
8. **Follow-up:** recording the timeline, creating a post-incident review, and updating the runbook.

Never write runbooks consisting solely of destructive or production-mutating commands without confirmation checks, rollback steps, and required permissions. High-risk operations require explicit approval procedures.

## 7. Complete `catalog-info.yaml` Example for Orders Service

The example below combines dashboards, alerts, PagerDuty, and TechDocs. URLs and IDs are illustrative; replace them with real endpoints, identifiers, and paths before use.

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-service
  title: Orders Service
  description: Backend service managing order lifecycle.
  tags:
    - java
    - spring-boot
    - production
  annotations:
    backstage.io/techdocs-ref: dir:.
    grafana/dashboard-selector: orders-service
    grafana/alert-label-selector: service=orders-service
    pagerduty.com/service-id: P123456
  links:
    - url: https://grafana.acme.example.com/d/abc123/orders-overview
      title: Monitoring Dashboard
      icon: dashboard
      type: monitoring
    - url: https://alertmanager.acme.example.com/#/alerts?filter=%7Bservice%3D%22orders-service%22%7D
      title: Alertmanager
      icon: alert
      type: alerting
    - url: https://backstage.acme.example.com/docs/default/component/orders-service/
      title: TechDocs - Orders Service
      icon: docs
      type: documentation
    - url: https://backstage.acme.example.com/docs/default/component/orders-service/runbooks/high-error-rate
      title: Runbook - High Error Rate
      icon: docs
      type: runbook
    - url: https://pagerduty.com/service-directory/P123456
      title: PagerDuty Service
      icon: alert
      type: incident-management
    - url: https://logs.acme.example.com/explore?var-service=orders-service
      title: Log Explorer
      icon: search
      type: logging
spec:
  type: service
  lifecycle: production
  owner: group:default/team-orders
  system: commerce-platform
```

When the Catalog ingests the descriptor, Backstage displays the metadata and links. Grafana and PagerDuty plugins must be installed and configured separately to read the annotations. Even if a plugin is not installed, static links still function as standard hyperlinks.

## 8. Incident Response Workflow from the Entity Page

A workflow can be organized as follows:

1. Open the affected Component in the Software Catalog.
2. Check dashboards to identify onset time, error rate, latency, saturation, and dependencies.
3. Open the alert card or Alertmanager to inspect the rule, labels, severity, and state.
4. Check PagerDuty to identify the incident, on-call responder, and timeline.
5. Open the runbook matching the alert or symptom.
6. Execute diagnosis and recovery steps per the runbook.
7. Return to the dashboard to confirm metrics have recovered and alerts have resolved.
8. Update the incident, record the root cause, and add follow-ups to the runbook.

```mermaid
flowchart TD
    A[Alert triggers] --> B[Open Component in Catalog]
    B --> C[Check dashboards and logs]
    C --> D[Check incident and on-call]
    D --> E[Open runbook by symptom]
    E --> F[Diagnose and recover]
    F --> G{Metrics stable?}
    G -->|No| C
    G -->|Yes| H[Resolve incident]
    H --> I[Post-incident review]
    I --> J[Update runbook and dashboard]
```

The Catalog serves as a navigation hub and provides ownership context. Production-changing operations are still executed in the operational tools subject to organizational permissions and processes.

## 9. Security and Access Control

Operational links and plugins often lead to production data. Permissions must be designed on both Backstage and target systems.

- Never write API tokens, integration keys, passwords, or private keys into entity YAML.
- Use a secret store or environment variables to configure backend/proxy credentials.
- Grant minimum read permissions to the Grafana service account when only dashboards and alerts are needed.
- Scope PagerDuty OAuth scopes to actual features; do not grant incident-creation rights if the portal only views on-call schedules and incidents.
- Do not embed dashboards via `iframe` without evaluating cookie, CSP, and browser accessibility risks.
- Do not treat hiding a link in Backstage as an authorization mechanism. Users who know the URL must still be authenticated by the target system.
- For internal runbooks, ensure TechDocs read permissions align with documentation security policies.
- Never include query strings containing sensitive info or personal data in link metadata.

If dashboard, incident, or runbook data has per-user access controls, check whether the plugin forwards user identity or uses a shared service account. A shared service account can expose broader data inside Backstage than a user's native permissions unless proper authorization is enforced.

## 10. Verifying Links and Integrations

After updating the descriptor and configuring plugins, run these checks:

### 10.1. Verifying Catalog Metadata

- Open the entity and confirm owner, System, tags, and links.
- Verify every URL has the right host, path, query filter, and environment.
- Verify annotations use exact keys and values.
- Confirm the descriptor was ingested by the Catalog after merging changes.

### 10.2. Verifying Grafana

- Backend proxy can reach the Grafana API.
- Token is read from secret/environment and does not appear in the frontend.
- Entity maps to the right Grafana host.
- Dashboard selector returns the expected dashboards.
- Alert selector matches rule labels or tags according to the alerting mode.
- If embedding dashboards, check `iframe`, cookies, and CSP.

### 10.3. Verifying PagerDuty

- Service ID in the annotation matches the PagerDuty service.
- Card shows on-call and incidents for the right service.
- If using multiple accounts, account mapping is accurate.
- If Create Incident is enabled, verify the integration key and API permissions.
- If using the Entity Processor, confirm the module is registered and syncing mappings properly.

### 10.4. Verifying TechDocs

- Entity has the TechDocs source annotation.
- Documentation has been built and published.
- Runbook pages open with the right content and do not return 404.
- Guides contain owner, recovery steps, verification steps, and escalation info.

## 11. Troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Links section not visible | Entity missing `metadata.links` or Catalog not refreshed | Check descriptor, YAML syntax, and ingestion status |
| Dashboard link opens wrong service | Incorrect URL or dashboard UID/selector | Verify dashboard in Grafana and fix metadata |
| Grafana card missing | Plugin not installed, extension disabled, or entity missing annotation | Check frontend plugin and version-specific annotations |
| Grafana API returns 401/403 | Invalid/expired token or service account lacks permissions | Check secret and grant minimum Viewer role |
| No dashboards in card | Selector does not match dashboard name/tag or wrong Grafana host | Check selector, host ID, and dashboard metadata |
| Alert card has no data | Unified Alerting vs. Legacy Alerting annotation mismatch | Use alert label selector for Unified Alerting or tag selector per legacy docs |
| Dashboard embed refused | Grafana disallows iframes or cookie/CSP blocks it | Check `allow_embedding`, `cookie_samesite`, and CSP policy before enabling embeds |
| PagerDuty card missing | Missing `service-id` or frontend/backend plugin unconfigured | Check annotation and backend plugin |
| PagerDuty shows wrong service | Incorrect Service ID or account mapping | Cross-check ID against PagerDuty service directory |
| Create Incident button disabled | Only `service-id` configured without integration key/write permission | Configure integration per docs and enable only when allowed |
| Runbooks not visible | TechDocs source unconfigured or site not published | Check `techdocs-ref`, build/publish status, and URL |
| Runbook link returns 404 | Wrong TechDocs path for namespace/entity/slug | Open page via portal and copy exact URL |
| Alert link opens too many alerts | Filter not scoped to service or label not unique | Use specific label selector and standardize label conventions |
| Link works only for some users | Users lack permissions on the target system | Check SSO, roles, and repository/tool permissions |
| Metadata merged but portal unchanged | Catalog has not ingested new version or processor errored | Refresh entity and inspect processing errors |

## 12. Guided Lab: Completing the Orders Service Operations Page

### Problem Statement

DEVOPS_BACKSTAGE needs to help Team Orders handle production alerts from a single entity page. Component `orders-service` needs dashboards, alerts, a PagerDuty service, and TechDocs runbooks.

### Step 1. Prepare Data Sources

- Choose a Grafana dashboard dedicated to Orders Service.
- Identify the alert rule label, such as `service=orders-service`.
- Identify the PagerDuty service ID.
- Create at least two runbooks: High Error Rate and Rollback Deployment.

### Step 2. Configure Grafana

- Install the community Grafana plugin.
- Configure the proxy and token in secrets/environment.
- Declare the Grafana host and Unified Alerting.
- Add the dashboard selector and alert label selector to the Component.

### Step 3. Configure PagerDuty

- Install the frontend and backend plugins.
- Map the Component using `pagerduty.com/service-id`.
- Verify on-call and active incidents.
- Configure Create Incident only if the organization permits triggering from the portal.

### Step 4. Configure TechDocs

- Write runbooks in the `docs` directory.
- Configure `backstage.io/techdocs-ref`.
- Build and publish TechDocs.
- Add direct links to the documentation home and both runbooks.

### Step 5. Test the Incident Flow

- Open the `orders-service` entity.
- Check the dashboard and alert cards.
- Check PagerDuty on-call and incidents.
- Open a runbook from Links.
- Verify URLs work with an authorized account.

### Completion Criteria

- [ ] Entity has links for dashboards, alert console, PagerDuty, and TechDocs.
- [ ] Grafana annotations match the instance and selectors.
- [ ] Grafana cards display dashboards/alerts for the right service.
- [ ] PagerDuty card maps the exact service and on-call schedule.
- [ ] Runbooks are published in TechDocs and open at valid URLs.
- [ ] Credentials do not appear in entity metadata or frontend bundles.
- [ ] Access permissions on target tools are verified.
- [ ] Responders can navigate from alert to dashboard, incident, and runbook in a clear flow.

### Self-Check Questions

**1. How does `metadata.links` differ from `metadata.annotations`?**

Links provide URLs for user navigation. Annotations provide identifiers or metadata read by plugins and integrations to decide what data to query or display.

**2. Why should the Catalog not store alert statuses directly?**

Alert states change continuously. The Catalog suits relatively stable metadata and relationships; plugins should fetch current state from monitoring and incident systems.

**3. Which annotations does the Grafana plugin use to filter dashboards and alerts?**

Per the community plugin, you can use `grafana/host-id` to pick an instance, `grafana/dashboard-selector` to filter dashboards, and `grafana/alert-label-selector` for Unified Alerting. Always check docs for your specific plugin version.

**4. Why must the Grafana token remain in the backend/proxy?**

So credentials are never exposed to browsers or portal users. The service account should also carry only required read permissions.

**5. Does `pagerduty.com/service-id` automatically enable Create Incident?**

No. The Service ID maps the entity to a PagerDuty service; creating incidents requires additional integration configuration and write permissions.

**6. Does `backstage.io/techdocs-ref` automatically generate links to individual runbooks?**

No. That annotation specifies the TechDocs documentation source. Use `metadata.links` to provide direct shortcuts to critical runbooks.

**7. How do you integrate a tool that lacks a Backstage plugin?**

You can add `metadata.links` pointing to URLs pre-filtered for the service. To display live data inside the entity page, you need an appropriate plugin or a custom plugin.

## References

- [Backstage — Descriptor Format of Catalog Entities](https://backstage.io/docs/features/software-catalog/descriptor-format/): roles of `metadata.links` and `metadata.annotations`.
- [Backstage — Creating the Catalog Graph](https://backstage.io/docs/features/software-catalog/creating-the-catalog-graph/): the Catalog as the hub linking entities with external tools and plugins.
- [Backstage Community Plugins — Grafana](https://github.com/backstage/community-plugins/tree/main/workspaces/grafana/plugins/grafana): Grafana cards, dashboard viewer, and plugin configuration.
- [Backstage Community Plugins — Embed dashboards](https://github.com/backstage/community-plugins/blob/main/workspaces/grafana/plugins/grafana/docs/embed-dashboards-on-page.md): `grafana/overview-dashboard` annotation and iframe requirements.
- [PagerDuty — Backstage Plugin Guide](https://docs.pagerduty.com/integrations/backstage-integration-guide): plugin installation, service mapping, Entity Processor, and annotations.
- [Backstage — TechDocs](https://backstage.io/docs/features/techdocs/): managing docs-like-code documentation and displaying runbooks in the portal.

## Conclusion

To link monitoring dashboards, alerts, and incident runbooks, DEVOPS_BACKSTAGE uses the Software Catalog as a unified entry point for every service. `metadata.links` provides direct paths to Grafana, Alertmanager, PagerDuty, and TechDocs, while `metadata.annotations` allows plugins to map entities to their corresponding dashboards, alerts, and incidents. Combining Grafana and PagerDuty cards with structured TechDocs runbooks enables developers to move seamlessly from symptom to on-call responder, execute recovery, and verify results straight from the service page—while keeping credentials managed on the backend and access enforced on every target system.
