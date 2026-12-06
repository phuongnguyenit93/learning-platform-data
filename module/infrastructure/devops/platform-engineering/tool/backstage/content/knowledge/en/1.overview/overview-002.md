# Internal Developer Portal and Self-Service Experience

## Learning Objectives

After this lesson, you will be able to:

1. Explain why organizations need an **Internal Developer Portal** as the number of services, teams, and DevOps tools grows.
2. Describe how **Backstage** connects the Software Catalog, ownership metadata, Software Templates, TechDocs, and plugins to create a self-service journey.
3. Distinguish the roles of the portal, the underlying technical platform, and the Platform Engineering team; identify which actions are read-only lookups and which require execution permissions.
4. Design a sample journey from discovering a service, scaffolding a service from a template, viewing documentation, to monitoring operations, with clear permission controls and evaluation criteria.

Within the **DEVOPS_BACKSTAGE** module, Backstage is an open-source framework for building a developer portal for applications and DevOps platforms. The overarching goal is to combine the **Software Catalog**, owner metadata, **Software Templates**, **TechDocs**, plugin development, DevOps tool integration, identity management, and secure portal deployment into a cohesive experience.

## 1. The Problem a Developer Portal Solves

An organization with just a few applications can usually locate repositories, documentation, and owners by asking colleagues directly. As the system grows into hundreds of services, APIs, pipelines, dashboards, and environments, this approach creates recurring problems:

- **Hard-to-find information:** Developers do not know which services already exist, where repositories live, or which APIs can be reused.
- **Unclear accountability:** When an incident occurs, it is unclear which team owns the system, what their contact channel is, or who is on call.
- **Fragmented creation workflows:** Creating a service requires requesting a repository, choosing a project layout, configuring CI/CD, adding monitoring, and asking someone else to provision infrastructure.
- **Scattered documentation:** Startup guides, architecture diagrams, runbooks, and deployment standards live across multiple wikis, repositories, or chat messages.
- **Growing support burden:** The platform team repeatedly handles identical requests instead of improving shared capabilities.

For example, a new developer needs to create an invoice API. They have to track down the current Spring Boot template, ask about repository naming conventions, contact the DevOps team for a pipeline, find where to register the service, and hunt for dashboards after deployment. These steps may be technically sound, but they create wait times, depend on tribal knowledge, and often lack consistent controls.

A developer portal provides **a structured starting point**: find existing services, view owners and docs, use approved creation templates, reach related tools, and track the results of your own actions.

## 2. How Do the Portal, Internal Platform, and Backstage Relate?

An **Internal Developer Portal (IDP)** is the interface and set of experiences that help developers discover, act, find support, and use technical capabilities provided by the organization.

An **Internal Developer Platform** is the collection of services, APIs, automation workflows, and infrastructure that support building, deploying, and operating software. Both concepts are frequently abbreviated as *IDP*; when discussing them, specify **portal** or **platform**.

**Backstage** provides the framework for building the portal: frontend, backend, plugin system, and core features. Git, CI/CD, cloud, Kubernetes, secret management, and observability systems continue to provide specialized execution capabilities; the portal integrates them into a shared journey.

| Developer Need | Matching Backstage Capability | Related Systems or Data Sources |
| --- | --- | --- |
| "Who owns `invoice-api`? Where is the source code?" | Software Catalog and entity metadata | `catalog-info.yaml`, Git provider, organization directory |
| "Create a new service meeting company standards" | Software Templates / Scaffolder | Git provider, starter repositories, CI/CD, provisioning APIs |
| "Read deployment guides and incident procedures" | TechDocs and documentation links | Markdown, MkDocs, built documentation storage |
| "Are pipelines, deployments, and alerts healthy?" | DevOps integration plugins | CI/CD, Kubernetes, monitoring, incident management |
| "Which resources am I allowed to create or modify?" | Sign-in, identity, permission framework | Identity Provider (IdP), permission policies, target system permissions |

A core trait of an effective portal is **reducing the number of repeated decisions** each application team has to make on their own. The Platform Engineering team builds reusable standard workflows, commonly called **golden paths**: recommended paths for creating, testing, deploying, and operating a class of software.

A golden path should be useful enough that product teams choose it willingly. Non-standard cases can still exist if appropriate approval and governance mechanisms are in place.

## 3. What Steps Make Up a "Self-Service" Experience?

**Self-service** means users can complete a standardized task through a UI or API with appropriate permissions, receive results, and know how to recover when a task fails. A button that merely opens a ticket for manual fulfillment only automates request submission; full self-service capability requires execution systems behind it.

A useful journey typically consists of five stages:

1. **Discover:** Find services, APIs, guides, or templates; identify owners and lifecycle status.
2. **Choose:** Review descriptions, input requirements, applicable standards, and required permissions.
3. **Execute:** Submit parameters to a workflow; the system executes defined steps via APIs or pipelines.
4. **Observe:** Track job status, errors, execution history, and links to created resources.
5. **Operate:** Open documentation, access dashboards, update metadata, handle incidents, and improve the service.

For instance, the "Create Spring Boot service" action should create a repository with standard structure, attach initial pipeline and documentation, register in the Catalog, and return links to the repository and service page. Depending on policy, cloud resource provisioning may be handled by a separate step requiring approval.

Questions that determine genuine self-service include: **who is allowed to use it**, **how inputs are validated**, **which system executes it**, **where results can be traced**, and **how failures are remediated**.

## 4. Functional Architecture: Backstage Connecting Systems

The following diagram illustrates the main roles without tying them to a specific deployment model or vendor:

```mermaid
flowchart TB
    DEV["Developers / Product Teams"] --> UI["Backstage Frontend"]
    IDP["Identity Provider / SSO"] -. "Sign in" .-> UI
    UI --> BACK["Backstage Backend and plugins"]
    POLICY["Permission policy"] -. "Permission decisions" .-> BACK

    BACK --> CAT["Software Catalog"]
    BACK --> SCAF["Software Templates / Scaffolder"]
    BACK --> DOCS["TechDocs"]
    BACK --> PLUG["DevOps Plugins"]

    GIT["Git repositories + metadata"] --> CAT
    SCAF --> GIT
    SCAF --> PIPE["CI/CD and resource provisioning APIs"]
    PIPE --> CLOUD["Cloud / Kubernetes"]
    GIT --> BUILD["CI documentation build"]
    BUILD --> STORE["Built documentation storage"]
    STORE --> DOCS
    PLUG --> OPS["Monitoring / CI/CD / Incident tools"]
```

In this architecture:

- **Frontend** is where users search and interact. **Backend** processes data and connects to external systems via plugins or integration services.
- **Catalog** aggregates metadata about software assets and their relationships. Metadata can be read from files in Git or other integrated sources.
- **Scaffolder** runs resource-creation steps such as rendering a starter project, publishing a repository, and registering an entity.
- **TechDocs** displays documentation written alongside source code. In the recommended deployment mode, CI/CD builds the documentation and publishes it to storage for Backstage to serve.
- **Plugins** extend the portal with UI, APIs, and domain integrations, such as showing test results or deployment details.
- **Identity, permissions, and auditing** must be designed end-to-end from portal actions down to target tool APIs.

The arrows represent **data flows or integration calls**, not an implication that every feature works automatically right after installing Backstage. Organizations must configure the corresponding data sources, connections, credentials, workflows, and policies.

## 5. Software Catalog: Finding the Right Software and Owner

The Software Catalog uses **entities** to represent technical and organizational assets. Common `kind` values include:

| Entity | Meaning and Examples |
| --- | --- |
| `Component` | A software unit such as a service, website, library, or pipeline |
| `API` | An interface provided or consumed, e.g., an invoicing REST API |
| `Resource` | Infrastructure dependency, e.g., a database or object storage |
| `System` | A group of components and resources serving one system |
| `Domain` | A business domain containing related systems |
| `Group` / `User` | Teams and members, supporting ownership metadata, navigation, and identity context |

Entities have reference names in the form **`kind:namespace/name`**, such as `component:default/invoice-api` or `group:default/team-billing`. Consistent naming and classification prevent duplicates and create meaningful relationships.

### Example Metadata for a Service

A repository can contain a `catalog-info.yaml` file:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: invoice-api
  title: Invoice API
  description: Service for issuing and querying invoices
  tags:
    - java
    - spring-boot
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/team-billing
  system: billing
```

Meaning of each part:

- `apiVersion` and `kind` indicate the format and entity type processed by the Catalog.
- `metadata.name` is the machine-readable identifier; `title` and `description` help users understand the service.
- `spec.type` classifies the component; `spec.lifecycle` describes its lifecycle stage.
- `spec.owner` indicates the team primarily responsible for the service; this is **ownership metadata** and does not by itself grant permissions to Git or Kubernetes.
- `spec.system` links the service to the `System` entity named `billing`; this relationship is fully meaningful when the entity is registered appropriately.
- `backstage.io/techdocs-ref: dir:.` specifies the TechDocs documentation source path relative to the entity descriptor file.

For an entity to appear in the Catalog, Backstage must **be configured to ingest the corresponding metadata source** or an operator must register the appropriate location. Simply creating the file in a repository does not guarantee the Catalog has read it.

The Catalog is useful when data is maintained: every component has a real owner, a searchable description, an accurate repository link, a clear lifecycle, and a process for handling retired services. Organizations can add `providesApis`, `consumesApis`, or `dependsOn` relations once related entities are modeled.

## 6. Software Templates: Turning Standard Processes into Creation Actions

Software Templates are typically found on the **`/create`** page. A template defines **user inputs**, **execution steps**, and **output links**. The Scaffolder processor calls built-in actions or the organization's custom actions.

The following template skeleton illustrates the main steps. This is an **illustrative example** and only works once the Backstage app has the Scaffolder plugin installed, Git integration, credentials, permissions, and the `./skeleton` directory configured:

```yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: spring-service
  title: Spring Boot Service
  description: Create a repository for a service following platform team standards
spec:
  owner: group:default/platform
  type: service
  parameters:
    - title: Service Information
      required: [name, owner, repoUrl]
      properties:
        name:
          title: Service Name
          type: string
        owner:
          title: Owning Team
          type: string
          ui:field: OwnerPicker
          ui:options:
            catalogFilter:
              kind: Group
        repoUrl:
          title: Repository
          type: string
          ui:field: RepoUrlPicker
          ui:options:
            allowedHosts: [github.com]
  steps:
    - id: fetchBase
      name: Render starter project
      action: fetch:template
      input:
        url: ./skeleton
        values:
          name: ${{ parameters.name }}
          owner: ${{ parameters.owner }}
    - id: publish
      name: Create repository
      action: publish:github
      input:
        repoUrl: ${{ parameters.repoUrl }}
    - id: register
      name: Register in Catalog
      action: catalog:register
      input:
        repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
        catalogInfoPath: /catalog-info.yaml
  output:
    links:
      - title: New repository
        url: ${{ steps.publish.output.remoteUrl }}
      - title: Service page
        icon: catalog
        entityRef: ${{ steps.register.output.entityRef }}
```

The `skeleton` directory must provide the actual source files, including `catalog-info.yaml` with values rendered from `values.name` and `values.owner`, project structure, startup instructions, and appropriate CI configuration. `fetch:template` generates the content, `publish:github` publishes the repository, and `catalog:register` registers the entity. If an action fails, users need to see the error and know which resources were already created to handle them.

In real-world organizations, golden paths can also add naming convention checks, policy configuration, security testing, dependency scanning, review requirements, or resource provisioning steps. High-impact steps require permission checks, scope limits, and activity audit trails.

## 7. TechDocs: Documentation Maintained Alongside the Source Code Lifecycle

TechDocs follows the **docs as code** approach: authors write Markdown in the repository, review via pull requests, and publish through a documentation build pipeline. For the entity in the example above, a minimal structure could be:

```text
invoice-api/
├── catalog-info.yaml
├── mkdocs.yml
├── docs/
│   ├── index.md
│   ├── architecture.md
│   └── runbook.md
└── src/
```

Illustrative `mkdocs.yml` file:

```yaml
site_name: Invoice API
nav:
  - Overview: index.md
  - Architecture: architecture.md
  - Runbook: runbook.md
plugins:
  - techdocs-core
```

Users open an entity in the Catalog and go to the Docs tab to read documentation. Experience quality depends on content conventions: describing purpose, local run instructions, API contracts, dependency diagrams, deploy/rollback procedures, observability dashboards, troubleshooting steps, and owner contacts.

For shared or production environments, consider the TechDocs deployment approach recommended in the official documentation: **CI/CD builds the documentation, pushes the built output to storage, and Backstage reads the content from there**. Building inside Backstage itself can be suitable for experimentation and onboarding.

## 8. Plugins and DevOps Tool Integration

Backstage is extended via plugins. A service page can bring together:

- **Source code details:** Repository, pull requests, recent changes.
- **Quality status:** CI results, tests, code quality, discovered vulnerabilities.
- **Operational status:** Deployments, environments, metrics, logs, alerts, and incidents.
- **Common actions:** Opening pipelines, viewing runbooks, creating test environments, or submitting automated requests.

A good integration answers a user's question right where they are viewing the service. For example, on the `invoice-api` page, a CI/CD plugin needs to identify the corresponding repository or project via metadata/annotations, handle missing data gracefully, and link back to the source system for full details.

**An aggregated info page does not equate to execution permission.** When a plugin allows running deployments or creating resources, the backend and target API must verify the requester's permissions, restrict actions by environment, and record audit logs. Never rely on hiding UI buttons to protect an API.

## 9. Real-World Journey: From Need to Managed Service

Suppose `team-billing` needs to create `invoice-api` using Backstage. The desired journey:

| Step | Developer Action | Verifiable Outcome |
| --- | --- | --- |
| 1. Discover | Search for "invoice", check existing services/APIs | Know whether to reuse or create a new one |
| 2. Choose template | Open the "Spring Boot Service" template and review prerequisites | Follow the organization's golden path |
| 3. Enter details | Fill in name, owning team, repository location | Inputs are validated, owner is clear |
| 4. Execute | Run the template with granted permissions | Repository and skeleton are created; task logs are available |
| 5. Register | Template registers `catalog-info.yaml` | `component:default/invoice-api` is discoverable |
| 6. Finalize | Check CI, add documentation, dashboards | Service has pipeline, TechDocs, and operational links |
| 7. Operate | Monitor alerts, update runbook and ownership | Team maintains accountability and up-to-date information |

This is a **target scenario**, not a claim that every Backstage installation has all steps out of the box. The ability to create pipelines, provision infrastructure, and show monitoring depends on the tools, plugins, and workflows the organization has integrated.

When designing self-service forms, ask for just enough information to automate safely. For instance, picking an owning team from the Catalog is less error-prone than entering free-form strings; selecting a production environment should be permission-checked and pass through an approval process if required by the organization.

## 10. Operating the Portal as an Internal Product

A developer portal has users, needs, a product lifecycle, and operational costs. The Platform Engineering team typically owns experience design, integration maintenance, user support, and golden path improvements. Application teams maintain the metadata, documentation, and service quality for what they own.

### Governance Principles

1. **Clear data sources:** Define which metadata comes from Git, HR/directory sources, CMDB, or target systems; specify who can update it and how it syncs.
2. **Accountable owners:** Assign appropriate `Group`/`User` entities and establish handover procedures during organizational changes or service decommissioning.
3. **Consistent identity:** Integrate SSO/IdP and map users to groups; distinguish portal identity from actual permissions in Git, cloud, and DevOps systems.
4. **Action- and resource-based permissions:** Define policies for reading sensitive data, running templates, creating repositories, deploying to production, and high-risk actions. Backstage provides a permission framework for integrating policies; organizations must configure and verify enforcement.
5. **Secret protection:** Keep tokens and credentials in a proper secret management mechanism; avoid placing them in metadata, public templates, logs, or task outputs.
6. **Observability and traceability:** Record task status, errors, actor, timestamp, and links to external resources; measure integration response times.
7. **Content maintenance:** Schedule reviews for stale metadata, documentation, broken links, missing owners, and outdated templates.

The portal often displays data managed by other systems. Therefore, it must handle cases where an external source fails, times out, lacks permissions, or changes its API: display an appropriate status, indicate the data source, and provide a support path. State-mutating workflows must be designed for safe retries, avoid creating duplicate resources, and handle partial execution outcomes.

### Choosing Effectiveness Metrics

| Metric | Suggested Measurement | Meaning |
| --- | --- | --- |
| **Catalog coverage** | Registered in-scope services / total confirmed in-scope services | Asset discoverability |
| **Metadata completeness** | % of entities with valid owner, description, lifecycle, repository link | Information quality |
| **Time to first service** | From request start to usable repository and pipeline | Onboarding/creation efficiency |
| **Template success rate** | Completed runs / initiated runs, distinguishing user cancellations | Self-service reliability |
| **Golden path adoption** | New services created via standard templates / total new services in scope | Standard adoption rate |
| **Documentation findability and usability** | % of entities with useful docs, search feedback, and broken-link rate | TechDocs quality |

Define a consistent scope and measurement window, and combine with qualitative feedback. For example, high login counts do not prove developers finish work faster; also track completion time, success rates, and post-task satisfaction.

### Viable Rollout Roadmap

**Phase 1 – Discovery:** Pick a few high-friction journeys, such as finding an owner, creating a service, or locating a runbook. Record current time and errors.

**Phase 2 – Catalog foundation:** Integrate sign-in, user groups, and metadata sources; standardize naming, entity kinds, owners, and lifecycles.

**Phase 3 – First golden path:** Build one complete Software Template with starter repository, CI, TechDocs, and Catalog registration. Pilot with a few teams that have a real need.

**Phase 4 – Controlled expansion:** Add operational plugins and prioritized workflows based on usage data; embed auditing, permissions, incident support, and metrics into governance processes.

## 11. Common Mistakes

- **Catalog is just a list of names:** Missing owners, documentation, and relationships force users back into asking via chat messages.
- **Template creates a repository but skips operations:** Lacks pipelines, run instructions, logging conventions, or Catalog registration; users end up doing too much manual finishing work.
- **Metadata is never updated:** Services get renamed, change teams, or are decommissioned, yet portal data retains old states.
- **Equating sign-in with authorization:** SSO-authenticated users do not automatically have permission to run every Scaffolder action or manage every resource.
- **Too many disconnected plugins:** Adding UI screens for every tool without tying data to services or developer needs.
- **No failure handling for tasks:** Unclear whether a repository was created, who cleans up, and how to retry safely.

When encountering these issues, review each user journey and its input/output data before adding more features.

## 12. Design Exercise

**Context:** An organization has three application teams using Git and CI/CD, several Spring Boot services, and scattered documentation. You need to propose the first self-service experience with Backstage.

**Tasks:**

1. Identify three questions each service's Catalog page must answer, including ownership and how to find documentation.
2. Write or sketch `catalog-info.yaml` for `invoice-api`, attaching `owner`, `lifecycle`, and a TechDocs annotation.
3. Describe the new-service form, required Scaffolder actions, and outputs the user receives.
4. Indicate where input validation, permissions, credentials, auditing, and error handling apply.
5. Choose two metrics to compare before and after launching the portal, explaining how to collect them.

**Completion criteria:** A colleague can use your design to answer "where to find what", "what to click to create new", "what you get after clicking", "who is accountable", and "how the system controls risk." In a demo environment, the best result is creating a repository via template, registering the entity, and reading the TechDocs page from the Catalog link.

## 13. Self-Check Questions

1. Why might centralizing links to many tools still fail to deliver genuine self-service?
2. What problem does `spec.owner` in the Catalog solve? Why are permission checks still needed in the backend and target systems?
3. Which steps connect a Software Template to an entity displayed in the Software Catalog?
4. How does TechDocs use documentation sources and publishing workflows?
5. If a template's success rate is low, which data and integration points would you inspect first?

**Hints:** Self-service requires completed, observable actions; owner is responsibility/metadata; Scaffolder renders → publishes → registers; TechDocs uses docs-as-code and can be built via CI/CD; for template errors, check inputs, permissions, action logs, Git connectivity, registration status, and created resources.

## References

- [Backstage – What is Backstage?](https://backstage.io/docs/overview/what-is-backstage/)
- [Backstage – Software Catalog descriptor format](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Backstage – Software Templates](https://backstage.io/docs/features/software-templates/) and [Writing Templates](https://backstage.io/docs/features/software-templates/writing-templates/)
- [Backstage – TechDocs](https://backstage.io/docs/features/techdocs/) and [TechDocs Architecture](https://backstage.io/docs/features/techdocs/architecture/)
- [Backstage – Permission Framework](https://backstage.io/docs/permissions/overview/)

Examples use illustrative syntax from Backstage documentation; plugin configurations, identity, permissions, and available actions must be verified against the Backstage version and organizational environment in use.
