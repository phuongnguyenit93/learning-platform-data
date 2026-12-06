# Designing Navigation Paths from the Catalog to Docs, APIs, and Operational Tools

## 1. Lesson Objectives

In the **DEVOPS_BACKSTAGE** module, Backstage is used to build a developer portal combining the **Software Catalog**, ownership metadata, **Software Templates**, and **TechDocs** into a self-service experience. The Software Catalog helps users locate Components, APIs, Resources, Systems, and Domains. However, a Component page becomes truly useful only when developers can navigate onward to related documentation, API contracts, source code, pipelines, dashboards, and runbooks.

This lesson belongs to the **Catalog UI** chapter and focuses on designing the journey from a Catalog entity to the resources developers need in daily work. The goal is to build navigation paths that are clear, consistent, contextual, and secure.

After this lesson, learners can:

- Distinguish internal links between Catalog entities from links to external systems.
- Declare links in `metadata.links` and use annotations for plugin integrations.
- Connect Components to TechDocs and API documentation.
- Design the Overview, Docs, APIs, CI/CD, and Operations areas on an entity page.
- Organize links to repositories, dashboards, logs, alerts, and runbooks.
- Verify access permissions, reliability, and link quality.

## 2. Starting from the Developer Journey

A developer typically opens the Catalog to answer a question and then needs to move to a follow-up action:

| Question | Needed Path |
| --- | --- |
| What does this service do and who owns it? | Overview, owner, System, and Domain |
| How do I run or develop this service? | TechDocs, README, and source repository |
| Which APIs does this service provide? | API entity, OpenAPI/AsyncAPI definition, and API Docs |
| Where is it built and deployed? | CI/CD pipeline, deployment dashboard |
| How is the service performing right now? | Monitoring dashboard, logs, alerts |
| What should I do during an incident? | Runbook, incident tool, and on-call page |

A good navigation path helps users understand **where they are going, why that resource relates to the entity, and who is responsible**. If a Catalog page only presents a long list of URLs, users have to guess which link is primary documentation, which is the production environment, and which is an outdated dashboard.

### General Navigation Model

~~~mermaid
flowchart TD
  Catalog["Software Catalog"]
  Entity["Component / API / Resource"]
  Overview["Overview<br/>owner, description, relations"]
  Docs["Documentation<br/>TechDocs, runbook"]
  Api["API<br/>contract, API Docs"]
  Delivery["CI/CD<br/>build, deploy"]
  Ops["Operations<br/>dashboard, logs, alerts"]
  Catalog --> Entity
  Entity --> Overview
  Entity --> Docs
  Entity --> Api
  Entity --> Delivery
  Entity --> Ops
~~~

Not every entity kind needs every tab. A shared library might need Source, Docs, and APIs; a database Resource might need dashboards, ownership, and a runbook; an API entity focuses on definitions and consumers.

## 3. Three Ways to Navigate from the Catalog

### 3.1. Entity Links: Links Declared by Owners

`metadata.links` is a list of links attached directly to an entity. This is the right mechanism for providing URLs users can open, such as a source repository, runbook, dashboard, CI pipeline, or operations page.

Example:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  namespace: commerce
  title: Payments API
  description: Payment transaction processing API for the commerce platform
  links:
    - url: https://github.com/acme/payments-api
      title: Source repository
    - url: https://grafana.example.com/d/payments/overview
      title: Payments dashboard
    - url: https://runbooks.example.com/commerce/payments
      title: Operations runbook
    - url: https://ci.example.com/projects/payments-api
      title: CI pipeline
spec:
  type: service
  lifecycle: production
  owner: group:commerce/payments-team
~~~

Basic fields of a link:

- `url`: target address.
- `title`: human-readable name shown to users.
- `icon`: icon identifier if the frontend supports the corresponding icon.
- `type`: link classification per application conventions/plugins.

`title` should describe the specific action or resource, such as "Production dashboard", "Deployment pipeline", or "On-call runbook". Avoid generic names like "Link 1", "More info", or "Other".

Entity links are display metadata. They do not automatically grant access to the target system and do not guarantee the user has permission to open the URL.

### 3.2. Entity Relations: Navigating Between Catalog Entities

When navigating from a Component to a System, Domain, API, Resource, or Group, prefer standard Catalog relations:

- `spec.system` links a Component to a System.
- `spec.owner` links a Component to a Group or User.
- `spec.providesApis` and `spec.consumesApis` describe provided/consumed APIs.
- `spec.dependsOn` describes dependencies on Components or Resources.

Example:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  namespace: commerce
spec:
  type: service
  lifecycle: production
  owner: group:commerce/payments-team
  system: system:commerce/commerce-platform
  providesApis:
    - api:commerce/payments-http
  dependsOn:
    - resource:commerce/payments-db
~~~

Relations allow the Catalog to generate bidirectional navigation and express semantic meaning. Users can open a System to discover its Components, or jump from an API to the component providing it. Do not duplicate a relation with a hard-coded URL if the Catalog already has a corresponding entity reference.

### 3.3. Plugin Integrations: Dynamic Data from Tools

Some plugins read annotations to determine which external system an entity belongs to, then render dynamic data such as workflows, deployments, Kubernetes workloads, or incidents. Example:

~~~yaml
metadata:
  annotations:
    github.com/project-slug: acme/payments-api
    backstage.io/techdocs-ref: dir:.
~~~

Annotations provide the key for plugins to identify the source. The plugin still needs to be installed, configured on the backend, given credentials, and authorized to access the corresponding service. Adding arbitrary annotations does not automatically create dashboards or integrations.

| Navigation Approach | Primary Data | When to Use |
| --- | --- | --- |
| `metadata.links` | Owner-declared URLs | Runbooks, dashboards, source, CI, and external tools |
| Entity relations | Entity references and Catalog relations | Owner, System, Domain, API, Resource, dependencies |
| Plugin integration | Annotations/config and dynamic API data | Build status, deployments, Kubernetes, incidents, SCM metadata |

## 4. Designing Links to TechDocs

TechDocs brings technical documentation into the developer portal. Documentation is typically written in Markdown with MkDocs and placed alongside the Component repository or in a configured documentation source.

### 4.1. Declaring the TechDocs Reference

Example repository layout:

~~~text
payments-api/
├── catalog-info.yaml
├── mkdocs.yml
├── docs/
│   ├── index.md
│   ├── architecture.md
│   ├── development.md
│   └── operations/
│       └── runbook.md
└── src/
~~~

In the entity descriptor:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  namespace: commerce
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:commerce/payments-team
~~~

`backstage.io/techdocs-ref` specifies the documentation source per TechDocs conventions. With `dir:.`, TechDocs looks for config/documentation in the repository directory processed by the configured builder. If documentation lives elsewhere or is centrally managed, use a reference matching your organization's layout and publishing model.

### 4.2. Structuring MkDocs

Example `mkdocs.yml`:

~~~yaml
site_name: Payments API
nav:
  - Overview: index.md
  - Architecture: architecture.md
  - Development: development.md
  - Operations:
      - Runbook: operations/runbook.md
plugins:
  - techdocs-core
~~~

Documentation should be structured by task:

- **Overview:** purpose, scope, owner, dependencies.
- **Architecture:** diagrams, data flows, and design decisions.
- **Development:** local setup, testing, and debugging.
- **API:** contracts, authentication, and usage examples.
- **Operations:** deployments, rollbacks, monitoring, alerts, and incident response.

### 4.3. Path from the Entity Page to TechDocs

When the TechDocs plugin is installed and configured, the entity page can display a Docs tab or TechDocs section. Users open documentation directly inside the portal rather than hunting for Markdown paths in Git.

You can also declare a separate runbook link in `metadata.links` if runbooks are managed in another system. Avoid creating two official documentation sources with diverging content; decide whether TechDocs or the runbook system is the source of truth for each documentation type.

### 4.4. Distinguishing TechDocs and External Documentation Links

| TechDocs | External Documentation Link |
| --- | --- |
| Content is published and rendered inside Backstage | Opens a website/document in an external system |
| Bound to entity via TechDocs reference | Attached via `metadata.links` or a plugin |
| Suited for versioned development, architecture, and operations guides | Suited for runbooks, policies, or docs managed on other platforms |
| Requires TechDocs builder/publisher and appropriate storage | Requires stable URLs and access permissions on the target system |

## 5. Designing Paths to APIs and API Docs

An API should be modeled as a separate entity when the contract has reuse value or needs independent ownership, versioning, or discovery.

### 5.1. Component Providing an API

In the Component:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  namespace: commerce
spec:
  type: service
  lifecycle: production
  owner: group:commerce/payments-team
  providesApis:
    - api:commerce/payments-http
~~~

### 5.2. API Entity Containing the Definition

Example API entity with an OpenAPI definition:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payments-http
  namespace: commerce
  title: Payments HTTP API
  description: API for creating and looking up payment transactions
spec:
  type: openapi
  lifecycle: production
  owner: group:commerce/payments-team
  definition: |
    openapi: 3.0.3
    info:
      title: Payments API
      version: 1.0.0
    paths:
      /payments:
        get:
          summary: List payments
          responses:
            '200':
              description: Successful response
~~~

In this example, the definition is embedded inline for illustration. For large APIs, you can manage a separate OpenAPI file in the repository and reference it as supported by the Catalog descriptor. Ensure the definition is complete and validated in CI.

### 5.3. Navigating from Component to API

When the Catalog ingests the Component and API, the `providesApi`/`apiProvidedBy` relations let users open the API entity from the Component and trace back to the Component providing the API. The API Docs plugin can render the definition in supported formats.

If the API is OpenAPI, AsyncAPI, or GraphQL, verify that the installed plugin/API definition renderer supports that type. Not every string in `spec.definition` is automatically rendered as interactive documentation.

### 5.4. When to Use Links Instead of an API Entity?

- Use an **API entity** when you need ownership, lifecycle, relations, discovery, and structured definitions.
- Use **metadata.links** when you only need to point to an existing external API docs page.
- You can use both: the API entity serves as the Catalog record, while an external link points to a consumer-facing portal/API gateway or sandbox.

## 6. Paths to CI/CD and Operational Tools

Operational tools typically live outside Backstage. The entity page serves as a contextual entry point:

| Area | Resources | Suggested Link Title |
| --- | --- | --- |
| Source | GitHub/GitLab repository, pull requests | Source repository |
| CI | Build history, pipelines | CI pipeline |
| CD | Deployment history, releases | Deployment dashboard |
| Monitoring | Service metrics, SLOs, latency, error rate | Production dashboard |
| Logging | Log explorer filtered by service | Service logs |
| Alerting | Alert group, on-call schedule | Alerts and on-call |
| Incident | Incident history, incident channel | Incident management |
| Operations | Runbooks, rollbacks, troubleshooting | Operations runbook |

Example metadata links:

~~~yaml
metadata:
  links:
    - url: https://github.com/acme/payments-api
      title: Source repository
    - url: https://ci.example.com/projects/payments-api
      title: CI pipeline
    - url: https://deploy.example.com/apps/payments-api
      title: Deployment history
    - url: https://grafana.example.com/d/payments/production
      title: Production dashboard
    - url: https://logs.example.com/explore?service=payments-api
      title: Service logs
    - url: https://runbooks.example.com/payments/overview
      title: Operations runbook
    - url: https://oncall.example.com/services/payments-api
      title: On-call schedule
~~~

The URLs above are examples. In real systems, use canonical URLs provided by each platform and verify that query parameters can be constructed safely. Never embed access tokens, API keys, or session credentials into URLs.

### Static Links vs. Dynamic Integrations

**Static links** simply open an external page. They fit when displaying data directly inside the Catalog is unnecessary.

**Dynamic integrations** use plugins to render data such as build status, deployments, Kubernetes resources, or incidents right on the entity page. This requires:

- The corresponding frontend/backend plugins.
- Annotations or entity metadata identifying the project/service.
- Backend credentials and access permissions to the tool.
- Host, API endpoint, and entity mapping configuration.
- Appropriate user permissions to view the data.

If you only need to open a dashboard, use a simple link. If you need aggregated status, entity-scoped filtering, and inline rendering, consider a plugin integration.

## 7. Organizing the Entity Page: Overview, Docs, APIs, CI/CD, and Operations

Entity pages should be designed around the questions developers want answered, not around the list of installed plugins.

Reference structure for a Component:

| Tab/Area | Content | Rendered Elements |
| --- | --- | --- |
| Overview | Description, owner, lifecycle, System, key links | About card, links card, relations |
| Docs | Development, architecture, operations guides | TechDocs content |
| APIs | Provided/consumed APIs, definitions | API relations, API Docs |
| CI/CD | Build, test, deploy, release | SCM/CI/CD plugins or links |
| Operations | Dashboards, logs, alerts, runbooks, incidents | Monitoring/operations plugins or links |

Do not create empty tabs when a plugin is unconfigured or an entity lacks data. Hide tabs by kind, annotation, or entity integration capability.

### Example Layout Using Pseudo-Configuration

~~~text
EntityPage(Component)
  Overview
    About
    OwnerAndRelations
    EntityLinks
  Docs
    TechDocsContent
  APIs
    ProvidedApis
    ConsumedApis
    ApiDefinitions
  CI/CD
    BuildStatus
    DeploymentHistory
  Operations
    ProductionDashboard
    ServiceLogs
    AlertsAndOnCall
    RunbookLinks
~~~

This is a conceptual layout description, not a runnable configuration file. The Backstage frontend can use Entity Page layouts and corresponding plugin extensions/components; exact imports and route registration depend on your frontend system version and installed plugins.

### Customizing by Kind

- **Component:** Overview, Docs, APIs, CI/CD, Operations.
- **API:** Definition, API owner, provider/consumer Components, external API portal.
- **Resource:** Overview, owner, dependent Components, database/queue dashboards, and runbooks.
- **System:** list of Components/APIs/Resources, Domain, owner, and system-level health.
- **Domain:** Systems, owner, and business domain documentation.

Customizing by kind ensures users see only information meaningful to the open entity.

## 8. Complete Example for Payments API

The following descriptor combines links to source, TechDocs, dashboards, pipelines, and related entities:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  namespace: commerce
  title: Payments API
  description: Payment transaction processing API for the commerce platform
  annotations:
    github.com/project-slug: acme/payments-api
    backstage.io/techdocs-ref: dir:.
  links:
    - url: https://github.com/acme/payments-api
      title: Source repository
    - url: https://ci.example.com/projects/payments-api
      title: CI pipeline
    - url: https://grafana.example.com/d/payments/production
      title: Production dashboard
    - url: https://runbooks.example.com/payments
      title: Operations runbook
spec:
  type: service
  lifecycle: production
  owner: group:commerce/payments-team
  system: system:commerce/commerce-platform
  providesApis:
    - api:commerce/payments-http
  dependsOn:
    - resource:commerce/payments-db
~~~

Once entities are registered and relations resolve successfully, users can:

1. Open Payments API from the Catalog.
2. View the owner, description, and Commerce Platform on Overview.
3. Open Docs to read TechDocs guides.
4. Open the API relation to view the OpenAPI definition.
5. Open the CI pipeline and Production dashboard.
6. Open the Operations runbook when investigating an incident.
7. Navigate to Payments Database via the dependency relation if permitted to view that entity.

## 9. Designing Resilient and Secure URLs

A link might work today and break after a project, dashboard, or authentication system changes. Apply these conventions:

- Use canonical URLs and HTTPS.
- Prefer stable permalinks over URLs containing temporary filters or session state.
- Use stable service identifiers or slugs in URLs.
- Never hard-code personal environments or localhost.
- Never embed tokens, passwords, API keys, or login credentials in query strings.
- Verify links when projects are renamed, repositories move organizations, or dashboards are migrated.
- Define an owner for each link type so everyone knows who is responsible for keeping it current.

### Development, Staging, and Production Environments

If you need to link multiple environments, name them clearly:

~~~yaml
metadata:
  links:
    - url: https://grafana.example.com/d/payments/dev
      title: Development dashboard
    - url: https://grafana.example.com/d/payments/staging
      title: Staging dashboard
    - url: https://grafana.example.com/d/payments/production
      title: Production dashboard
~~~

Do not label a link generically as "Dashboard" if users cannot tell which environment it opens. For production data, consider access permissions and warnings when links lead to tools capable of modifying live systems.

### Links Are Not an Authorization Mechanism

Displaying a URL in Backstage does not mean the user is authorized on the target system. Grafana, CI/CD, logging platforms, incident managers, and SCM providers must still authenticate and authorize independently. If a plugin proxies data through the Backstage backend, the plugin must check permissions before returning data.

Do not rely on hiding links in the frontend to protect APIs or dashboards. Permissions must be enforced by the system owning the resource.

## 10. Governance Rules for metadata.links and Annotations

To prevent the Catalog from becoming a graveyard of stale URLs, the organization should define:

| Rule | Guideline |
| --- | --- |
| Link title | Concise, describing destination and environment |
| URL | HTTPS, canonical, free of credentials |
| Count | Keep frequently used links; group rarely used links inside docs |
| Owner | Service owner is responsible for updating entity links |
| Classification | Use `title`/`type`/`icon` consistently if supported by frontend |
| Annotations | Use only keys understood by plugins/integrations |
| Validation | CI or periodic checks for URLs and link health |
| Changes | Update in the same pull request when switching systems/tools |

Avoid dumping every endpoint, environment, and tool into one huge list. Pick navigation paths that help developers complete common tasks; specialized resources can live inside TechDocs.

### How Metadata Links and Annotations Differ

- **Links** direct users to a page or resource.
- **Annotations** supply machine-readable metadata for plugins/integrations.
- **Relations** express semantic relationships between entities in the Catalog.

Example:

~~~yaml
metadata:
  annotations:
    github.com/project-slug: acme/payments-api
    backstage.io/techdocs-ref: dir:.
  links:
    - url: https://github.com/acme/payments-api
      title: Source repository
~~~

The GitHub annotation can be used by the GitHub plugin to identify the project; the Source repository link helps users open the URL. Both fields may point to the same repository while serving different consumers.

## 11. Checking Navigation Path Quality

Before merging descriptors or Entity Page changes, check across these layers:

| Layer | Questions |
| --- | --- |
| Metadata | Are titles clear? Are URLs canonical? Are there any secrets in links? |
| TechDocs | Is the annotation right? Do docs build/publish cleanly? Do internal doc links work? |
| API | Does the API entity have a valid definition? Do Component relations resolve? Does the renderer support the format? |
| SCM/CI | Do repository/pipeline links point to the right project and branch? |
| Operations | Do dashboards/logs/alerts match the right service and environment? |
| Permissions | Do users have access to target systems? Do backend plugins enforce permissions? |
| Freshness | Do links still exist after project/tool changes? |
| UX | Are link titles understandable? Are there empty tabs or duplicate links? |

You can add automated checks in CI:

- Parse YAML and validate Catalog descriptors.
- Verify URLs use HTTPS and domains belong to the organization's allowlist.
- Verify URLs contain no credentials.
- Check required link fields per Component type.
- Validate API definitions and TechDocs builds.
- Report unreachable URLs (with controlled checks, avoiding unsafe calls to internal endpoints).

An HTTP 200 does not guarantee a link points to the right resource; an endpoint might require login or return a redirect page. Combine automated checks with service owner reviews.

## 12. Troubleshooting

| Symptom | Possible Cause | How to Resolve |
| --- | --- | --- |
| Entity does not display links | Descriptor not refreshed, malformed links, or entity page omits link card | Check metadata and layout |
| TechDocs tab does not appear | Plugin not installed/configured or wrong annotation | Check TechDocs plugin, builder/publisher, and reference |
| TechDocs opens with no content | Build/publish failed or wrong docs path | Check `mkdocs.yml`, docs directory, and publisher logs |
| API entity does not appear | API descriptor not registered or wrong reference | Check location, kind, namespace, name |
| API Docs fails to render | Invalid definition or unsupported format | Validate OpenAPI/AsyncAPI and renderer |
| Dashboard opens wrong service | Hard-coded wrong slug or wrong entity mapping | Update metadata and plugin mapping |
| Link returns 401/403 | User lacks permission on target system | Grant permissions in owning system; never embed credentials in URLs |
| Link returns 404 | Project/dashboard moved or deleted | Update canonical URL and owner |
| Plugin shows no data | Missing annotation, backend config, or credentials | Check integration, permissions, and logs |
| Tab renders empty | Entity lacks capability or integration is not ready | Conditionally hide tab or show explanatory state |

## 13. Hands-on Exercise

**Scenario:** The Commerce team wants the Payments API Catalog page to serve as the entry point for developers and on-call engineers. The page needs to link to:

- GitHub repository.
- TechDocs covering development guides and runbooks.
- OpenAPI contract.
- CI pipeline and deployment history.
- Production dashboard, logs, and on-call schedule.
- Commerce Platform System and Payments Team owner.

**Requirements:**

1. Write a Component descriptor with links, annotations, owner, System, and dependencies.
2. Create an API entity with an OpenAPI definition and link it via `providesApis`.
3. Declare the TechDocs reference and `mkdocs.yml` structure.
4. Design the Entity Page with Overview, Docs, APIs, CI/CD, and Operations.
5. Distinguish static links, Catalog relations, and plugin integrations.
6. Name URLs clearly across dev/staging/production environments.
7. Identify the source of truth and the owner responsible for updating each link.
8. Design CI checks for links, API definitions, and TechDocs.
9. Verify permissions on target systems and ensure no secrets are placed in URLs.

**Completion criteria:** Developers opening Payments API from the Catalog can find source, docs, API contracts, pipelines, dashboards, and runbooks; relations to System/owner render properly; links have clear, environment-specific names, contain no credentials, and have clear owners.

## 14. Pre-Production Checklist for Entity Pages

- [ ] Overview displays description, owner, lifecycle, and key relations.
- [ ] `metadata.links` contains only URLs valuable to users.
- [ ] Links have titles describing destination and environment.
- [ ] TechDocs reference is valid and documentation builds/publishes successfully.
- [ ] API entity has a valid definition and relation to the Component.
- [ ] CI/CD links point to the right repository/project/branch.
- [ ] Dashboards, logs, alerts, and runbooks point to the right service.
- [ ] Tabs appear only when the entity has matching data or integrations.
- [ ] Annotations use only conventions supported by plugins.
- [ ] No secrets or session credentials exist in URLs.
- [ ] Permissions are enforced on the backend and target systems.
- [ ] Owners are responsible for updating links when systems change.
- [ ] CI checks exist for URLs, API definitions, and TechDocs.

## 15. Takeaways

Good navigation design starts from the developer journey. Use **entity relations** to move between Component, System, API, Resource, and Group; use **metadata.links** to open external docs or tools; use **annotations and plugin integrations** when dynamic data is needed. TechDocs fits development/architecture/operations guides; API entities hold structured contracts; CI/CD, dashboard, log, and runbook links guide users to operational tools. Clear link titles, resilient URLs, target-system permissions, and active ownership make the Catalog a trustworthy entry point.

## References

- [Backstage — Software Catalog Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Backstage — Well-known Annotations](https://backstage.io/docs/features/software-catalog/well-known-annotations/)
- [Backstage — Software Catalog](https://backstage.io/docs/features/software-catalog/)
- [Backstage — TechDocs](https://backstage.io/docs/features/techdocs/)
- [Backstage — API Docs](https://backstage.io/docs/features/api-docs/)
- [Backstage — Catalog Frontend](https://backstage.io/docs/features/software-catalog/catalog-customization/)
- [Backstage — Software Catalog API](https://backstage.io/docs/features/software-catalog/software-catalog-api/)
