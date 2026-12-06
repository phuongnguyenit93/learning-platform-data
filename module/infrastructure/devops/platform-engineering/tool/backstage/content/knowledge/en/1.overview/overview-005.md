# Relationship Between Software Catalog, Software Templates, TechDocs, and Plugins in Backstage

## 1. The Big Picture

Backstage is a platform for building an **internal developer portal**. Within the `DEVOPS_BACKSTAGE` module, the goal is to combine software information, ownership, project scaffolding actions, technical documentation, and DevOps tools into a single self-service experience. Four concepts frequently appear together while serving distinct responsibilities:

| Component | Primary Question Addressed | Typical Data or Output |
| --- | --- | --- |
| **Software Catalog** | "What software do we have and who is responsible for it?" | `Component`, `API`, `System`, `Resource`, `Group` entities; metadata, relations, and links |
| **Software Templates / Scaffolder** | "How do we create a new service following organizational standards?" | Forms, source initialization steps, repository creation, and entity registration |
| **TechDocs** | "Where do we find and read technical guides for a service?" | Markdown documentation built into a static site and attached to an entity |
| **Plugins** | "Which systems should the portal integrate with and extend into?" | Pages, tabs, info cards, APIs, and integrations such as CI/CD, Kubernetes, and observability |

**Key idea:** Catalog describes and connects objects; Templates create objects and initial resources; TechDocs presents knowledge attached to objects; plugins are the extension mechanism that connects and expands these capabilities. Architecturally, Catalog, Scaffolder, and TechDocs themselves are implemented as Backstage plugins.

An end-to-end example: `payments-team` creates the `payment-api` service from a Software Template. Scaffolder generates a repository containing `catalog-info.yaml`, `mkdocs.yml`, and `docs/index.md`; a workflow step registers the service in the Catalog. Afterward, the `payment-api` entity page displays the owning team, API relationships, TechDocs documentation link, and tabs provided by CI/CD or Kubernetes plugins once integrated.

## 2. Architectural Relationships and Data Flow

```mermaid
flowchart LR
    U["Developer"] --> T["Software Templates / Scaffolder"]
    T -->|"Generate code and publish"| R[("Git Repository")]
    T -->|"catalog:register"| C["Software Catalog"]
    R -->|"catalog-info.yaml: metadata source"| C
    R -->|"Markdown + mkdocs.yml"| B["TechDocs build / CI"]
    B -->|"Publish static docs"| S[("Docs Storage")]
    C --> E["Catalog Entity Page"]
    E -->|"Entity ref and techdocs-ref"| D["TechDocs Reader"]
    S --> D
    E --> P["Additional plugins: CI/CD, Kubernetes, Monitoring"]
    P --> X["External DevOps tool APIs"]
```

The diagram depicts a **typical fully configured flow**, not automatic out-of-the-box behavior in every Backstage instance. For example, the `catalog:register` step only runs if the template defines it; TechDocs building and publishing must be configured; a Kubernetes plugin cannot show useful data until clusters are connected and entities are properly mapped.

Two usage paths must be distinguished:

1. **Creation path (write path):** User opens `/create` → runs Template → Scaffolder creates repository → registers metadata in Catalog → documentation pipeline builds docs → additional plugins query related data.
2. **Discovery and operations path (read path):** User finds an entity in Catalog → checks owning team and dependencies → opens TechDocs or plugin tabs to read docs, view pipelines, deployments, and operational status.

The Catalog serves as the **identity anchor** across screens via entity references such as `component:default/payment-api`. Git repositories hold source code and usually metadata declarations, while CI/CD, Kubernetes, Git, and monitoring systems remain the authoritative operational data sources.

## 3. Software Catalog: The Junction Between Metadata and Features

### 3.1. What Is an Entity?

Backstage represents an object using an **entity descriptor**, typically written in `catalog-info.yaml`. Common root fields include:

- `apiVersion`, `kind`: Identify the entity schema and type; for example, `kind: Component` for a service.
- `metadata.name`, `metadata.namespace`: Identify the object; namespace typically defaults to `default`.
- `metadata.description`, `metadata.tags`, `metadata.links`, and `metadata.annotations`: Information supporting display or integrations.
- `spec`: Kind-specific fields, such as `type`, `lifecycle`, `owner`, `system`, `providesApis`, `dependsOn`.

Example `catalog-info.yaml` for a service:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-api
  description: Payment processing API for the commerce system
  annotations:
    backstage.io/techdocs-ref: dir:.
  tags:
    - java
    - spring-boot
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
  system: commerce
  providesApis:
    - api:default/payment-public-api
```

References `group:default/payments-team`, `system:default/commerce`, and `api:default/payment-public-api` link to their respective entities; groups, systems, and APIs must be declared and registered so users can navigate seamlessly. `spec.owner` records the **accountable team** and drives `ownedBy/ownerOf` relations; this field alone does not grant the team access permissions in GitHub, Kubernetes, or Backstage.

### 3.2. Where Does the Catalog Get Information?

The Catalog reads entity descriptors from registered **Locations**, entity providers, or registration flows triggered by plugins. The system processes, normalizes, and stores entities and relations to power search, filtering, and rendering.

**The Catalog is not a runtime replica of infrastructure.** Metadata such as service name, owner, or parent system lives in the Catalog; pod status, latest deployments, or pipeline outcomes are usually fetched by plugins from their respective systems. Thus, having a service name in the Catalog does not mean CI/CD, Kubernetes, or TechDocs plugins are ready.

### 3.3. Relationships and Shared Identity

An entity can reference other entities via `spec.system`, `spec.providesApis`, `spec.consumesApis`, `spec.dependsOn`, or `spec.owner`. For instance, `payment-api` belongs to `commerce`, is owned by `payments-team`, and provides `payment-public-api`. The Catalog page can display these relationships so operators can trace dependencies or support contacts.

Plugins use metadata and entity references as **navigation context**. They can read annotations, labels, or relation info to decide which external data to query. This lets a single service page unify diverse data despite coming from different sources.

## 4. Software Templates: Embedding Standards into the Creation Flow

### 4.1. A Template Is Also an Entity

A Software Template is described using `kind: Template` and typically uses `apiVersion: scaffolder.backstage.io/v1beta3`. A template has `metadata` for display on the Create page, `spec.parameters` defining the form, and `spec.steps` specifying the **Scaffolder actions** to run. Templates are registered in the Catalog so Scaffolder can discover and present them to users.

The bidirectional relationship works as follows:

- **Catalog → Templates:** The Catalog stores `Template` entities so users can find creation workflows.
- **Templates → Catalog:** A Scaffolder workflow can call `catalog:register` after creating a repository, turning the output into a searchable entity in the Catalog.

Do not confuse a **Template entity** (a blueprint for creating software) with a **Component entity** (software that has been created or declared). They have different lifecycles and purposes.

### 4.2. Example Template Creating a Service with Metadata and Docs

The `template.yaml` below illustrates the core structure. The example assumes the organization has configured GitHub integration, publish permissions, the Scaffolder plugin, and a `./skeleton` directory containing starter source code.

```yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: spring-service-with-docs
  title: Create Spring Boot service with TechDocs
  description: Create repository, Catalog descriptor, and prepare docs
spec:
  owner: group:default/platform-team
  type: service
  parameters:
    - title: Service Information
      required:
        - name
        - repoUrl
      properties:
        name:
          title: Service Name
          type: string
          description: Used as the component name in the Catalog
        repoUrl:
          title: Repository Location
          type: string
          ui:field: RepoUrlPicker
          ui:options:
            allowedHosts:
              - github.com
  steps:
    - id: fetch
      name: Render skeleton
      action: fetch:template
      input:
        url: ./skeleton
        values:
          name: ${{ parameters.name }}
    - id: publish
      name: Create repository
      action: publish:github
      input:
        repoUrl: ${{ parameters.repoUrl }}
        description: Service created from Backstage
        defaultBranch: main
    - id: register
      name: Register Component
      action: catalog:register
      input:
        repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
        catalogInfoPath: /catalog-info.yaml
  output:
    links:
      - title: Repository
        url: ${{ steps.publish.output.remoteUrl }}
      - title: Component in Catalog
        icon: catalog
        entityRef: ${{ steps.register.output.entityRef }}
```

Inside the skeleton directory, `catalog-info.yaml` can use template variables such as `${{ values.name }}` for `metadata.name`. You can also pre-populate `mkdocs.yml`, `docs/index.md`, docs build/publish pipelines, CI configs, and other project conventions. This snippet intentionally keeps inputs minimal to highlight the relationships; real environments should add Catalog owner selection, naming validation, and repository policies.

Execution sequence:

1. Scaffolder receives user inputs and substitutes variables in the skeleton.
2. The `publish:github` action pushes rendered contents to a repository.
3. The `catalog:register` action registers the `catalog-info.yaml` path in that repository with the Catalog.
4. Catalog ingests metadata; on success, the new entity appears in search and detail views.
5. If the skeleton includes valid TechDocs configuration and the documentation build workflow works, the entity's Docs link opens the published content.

**Important limitation:** Scaffolder executes declared steps; it does not automatically create repositories, register entities, deploy apps, or publish TechDocs unless the template specifies those steps and the environment provides the corresponding actions and integrations.

## 5. TechDocs: Documentation Attached to Catalog Entities

TechDocs follows a **docs-as-code** approach: Markdown documentation is managed alongside source code and typically uses MkDocs to generate static HTML. The Catalog supplies the entity and annotation linking to the doc source; TechDocs provides the build, storage, and reading mechanisms.

In the `payment-api` example, a minimal repository can be structured as:

```text
payment-api/
├── catalog-info.yaml
├── mkdocs.yml
├── docs/
│   └── index.md
└── src/
    └── ...
```

Illustrative `mkdocs.yml` file:

```yaml
site_name: Payment API
nav:
  - Overview: index.md
plugins:
  - techdocs-core
```

Annotation in `catalog-info.yaml`:

```yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:.
```

The `dir:.` value tells TechDocs to locate documentation sources in the same directory as the descriptor. The `mkdocs.yml` config specifies Markdown files and navigation structure. When opening the Docs tab, TechDocs Reader uses the entity identifier to request the corresponding static documentation files from `techdocs-backend`.

Two common build approaches:

| Build Mode | Mechanism | Best Suited For |
| --- | --- | --- |
| `techdocs.builder: local` | Backstage backend can build docs on demand when visited | Learning, experimentation, simple deployments |
| `techdocs.builder: external` | Repository CI/CD builds and publishes to storage; Backend reads the output | Recommended for production; easier resource control and stability |

In production, built outputs can be stored in S3, Google Cloud Storage, or Azure Blob Storage; restrict write access to pipelines and read access to the TechDocs backend. The annotation only **links the source**; by itself it does not guarantee docs were built, published, or authorized for viewing.

## 6. Plugins: The Extension Layer Connecting Catalog, Templates, and TechDocs

Backstage is composed of many plugins. From an end user's perspective:

- **Catalog plugin** provides the discovery screen and entity detail pages; Catalog backend processes metadata.
- **Scaffolder plugin** provides the Create form, task history, and executes resource-creation actions.
- **TechDocs plugin** provides the documentation reader; TechDocs backend serves built content.
- **Other DevOps plugins** add relevant data or actions such as build status, deployments, monitoring, and infrastructure management.

A plugin can be a **frontend plugin** (pages, React components, extensions, frontend APIs), a **backend plugin/module** (APIs, service integration logic, background processing), or a combination of both. A backend module can add processors to the Catalog, actions to Scaffolder, or extension points supported by the plugin system. On the entity UI, plugins can conditionally attach tabs or cards based on app configuration.

For example, a CI/CD plugin can use `payment-api`'s repository link or annotation to find the matching pipeline; a Kubernetes plugin can use annotations, namespaces, and cluster configurations to show workloads. **The entity page supplies context**, while each plugin still requires its own access permissions, configuration, APIs, and data mappings.

Backstage versions vary in how frontend and backend plugins are configured. The new frontend system uses plugins and extensions; the new backend system uses backend plugins, modules, services, and extension points. Therefore, when writing plugins, follow the exact APIs of the Backstage version you are deploying; do not assume a plugin config snippet from an older architecture applies unchanged to a newer app.

### Responsibility Boundaries to Remember

| Need | Responsible Component | Do Not Assume |
| --- | --- | --- |
| Identify who owns a service | `Component.spec.owner` and Catalog relations | Owners automatically have admin permissions in other systems |
| Create a properly structured repository | Template + Scaffolder actions + Git integration | Every Template can publish out of the box |
| Register a service after creation | `catalog:register` or another Catalog ingestion mechanism | New repositories always appear in the Catalog |
| Display operational guides | Catalog annotation + TechDocs build/storage/reader | Adding the annotation alone renders full Docs |
| View real pipelines and workloads | Matching plugin + API + mapping metadata | Catalog tracks runtime status itself |
| Control access to portal, actions, and docs | Auth, permissions, identity, integration and storage configs | `spec.owner` replaces authorization policies |

## 7. Practical Scenario: A New Service Going Live

Suppose a company wants teams to self-serve standardized Spring Boot services.

**Platform team setup phase:** Prepare `Group` entities for teams; build a Template whose skeleton includes `catalog-info.yaml`, `mkdocs.yml`, and initial operational guides; install Catalog, Scaffolder, TechDocs, and required plugins; configure Git integrations, actions, and permissions; set up the TechDocs build/publish pipeline. If deployment visibility is needed, integrate Kubernetes/CI/CD plugins and matching annotations or link configs.

**Developer self-service phase:** A user visits Create and enters `payment-api`, repository details, and owning team; Scaffolder runs actions, generates source code, and registers in the Catalog. The team adds code, docs, API entities, and needed relations. The Catalog becomes where others discover the service and responsible team; TechDocs provides usage guides and runbooks; operational plugins surface data from real systems.

**Change and maintenance phase:** When ownership transfers to another team, update source metadata and let the Catalog sync. When documentation changes, update Markdown and rerun the docs pipeline. When CI/CD tools change, update or swap plugins/integrations. The four parts connect through shared identifiers and configs, yet each maintains its own update cadence.

### Common Integration Troubleshooting

| Symptom | Where to Check First | Remediation |
| --- | --- | --- |
| Template does not appear at `/create` | Template entity, Location, Catalog processing status, visibility permissions | Register/refresh template, verify `kind` and Scaffolder plugin |
| Repo created successfully but Component missing | Scaffolder task logs, `catalog:register` action, `catalog-info.yaml` path | Inspect output URL, entity processing errors, and repo read permissions |
| Component exists but Docs are missing | `backstage.io/techdocs-ref` annotation, `mkdocs.yml`, TechDocs plugin | Fix docs source, ensure TechDocs frontend is mounted on the entity page |
| Docs tab exists but page fails to load | Build/publish job, storage, `techdocs-backend` config, and read permissions | Rerun docs pipeline, verify paths and storage access |
| Entity page lacks CI/Kubernetes status | Plugin config, credentials, annotations/labels, or entity mappings | Connect the right system and operational objects |
| Owner displays correctly yet action is denied | Identity and Backstage permission policy or target system permissions | Verify actual permissions; never infer permissions from owner metadata |

Diagnose these failures along component boundaries. For instance, when Docs fail to open, editing `spec.owner` will not fix a TechDocs build or storage issue.

## 8. Designing an Extensible Backstage Portal

To keep the self-service experience consistent, the platform team should standardize entity naming, namespaces, owners, lifecycles, annotations, and skeleton layouts; embed those conventions into Templates so new services carry standard metadata automatically. Enforcing conventions in Templates only covers **new creation flows**, so existing repositories still require dedicated onboarding, ingestion, and Catalog remediation processes.

Access control must span multiple layers: user identity, Backstage permission framework, backend API permissions, Git provider permissions, credentials used when Scaffolder executes actions, infrastructure cluster access, and TechDocs storage. Never tie runtime privileges directly to `spec.owner` without independent policies and authentication/authorization checks.

You can evaluate the portal using measurable indicators: percentage of services with valid `owner`, percentage of entities with accessible Docs, Template task completion rate, time from "Create" to Component visibility, and coverage of operational plugins. These layer-specific metrics pinpoint bottlenecks instead of treating the portal as a monolithic screen.

## 9. Knowledge Verification Exercise

Sketch the workflow to create `inventory-service` with Backstage, requiring a repository with operational docs, a `Component` entity owned by `inventory-team`, and a pipeline status view.

1. List the files required in the skeleton; specify where owner and the TechDocs annotation are declared.
2. Identify which action creates the repository, which action registers the Component in the Catalog, and which step builds/publishes Docs.
3. Distinguish data stored by the Catalog from data the CI/CD plugin must fetch from an external provider.
4. Explain what happens if `catalog:register` is omitted from the template or if `techdocs.builder: external` is enabled before the pipeline publishes docs.
5. Describe how to verify permissions for a user who wants to create a repository and read the service's documentation.

**Completion criteria:** Learners can trace Template → Repository → Catalog → TechDocs/plugins, identify the entity acting as the anchor, state required configuration steps, and explain why metadata ownership differs from actual access permissions.

## Official References

- [Backstage: Software Catalog – Entity Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Backstage: Well-known Relations between Catalog Entities](https://backstage.io/docs/features/software-catalog/well-known-relations/)
- [Backstage: Software Templates](https://backstage.io/docs/features/software-templates/)
- [Backstage: Writing Templates](https://backstage.io/docs/features/software-templates/writing-templates/)
- [Backstage: TechDocs – Creating and Publishing](https://backstage.io/docs/features/techdocs/creating-and-publishing/)
- [Backstage: TechDocs Architecture](https://backstage.io/docs/features/techdocs/architecture/)
- [Backstage: Frontend Plugins](https://backstage.io/docs/frontend-system/architecture/plugins/)
- [Backstage: Backend System Architecture](https://backstage.io/docs/backend-system/architecture/index/)
