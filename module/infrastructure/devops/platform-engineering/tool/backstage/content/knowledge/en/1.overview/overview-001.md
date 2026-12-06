# What Backstage Is and Its Role in Platform Engineering

## 1. Context: Why Do We Need a Developer Portal?

When a system has only a few applications, developers can usually find source code, documentation, deployment procedures, and owners by asking colleagues. However, when an organization has dozens or hundreds of services, information becomes scattered across many places: GitHub/GitLab stores source code; Jenkins, GitHub Actions, or GitLab CI runs pipelines; Kubernetes operates workloads; observability tools hold logs and metrics; wikis contain documentation; and identity management systems store user groups.

To make a change to a service, an engineer may have to answer these questions one by one:

- **What is this service, what stage is it in, and which system does it belong to?**
- **Which team is responsible?** Who do I contact during an incident or when an API change is needed?
- **Where are the source code, documentation, pipelines, dashboards, and runtime environments?**
- **Where do I start if I want to create a new service that meets company standards?**
- **How can I access tools without memorizing the infrastructure layout?**

Finding answers to these questions manually creates *cognitive load* and lengthens the time from idea to production-ready software. *Platform engineering* addresses this problem with an internal platform that provides a unified interface, conventions, and self-service workflows.

**Backstage** is an open-source framework for building a **developer portal** and is commonly used as the experience layer of an **Internal Developer Platform (IDP)**. Backstage originated at Spotify and is developed as an open-source project. Instead of forcing users to open separate, disconnected systems, Backstage provides a single entry point to discover software, understand ownership, scaffold projects from templates, read documentation, and navigate to operational tools.

> **Key takeaway:** Backstage is a framework for building a portal and self-service experience for development teams. It connects information and workflows across existing tools; actual infrastructure provisioning, application deployment, or access granting is still performed by the integrated systems according to the organization's configuration and policies.

Within the **DEVOPS_BACKSTAGE** module, we will use Backstage to learn how to combine the Software Catalog, ownership metadata, Software Templates, and TechDocs; then extend it with plugins, integrate DevOps tooling, manage identity, and operate the portal securely.

## 2. Where Does Backstage Fit in a Platform Engineering System?

An IDP typically includes many components: standardized project templates, CI/CD services, Infrastructure as Code (IaC), Kubernetes or a runtime platform, secret management, observability, security policies, and a developer-facing interface. Backstage fits the role of the **interaction and discovery layer** of an IDP.

| Component | Primary Responsibility | Examples |
| --- | --- | --- |
| Developer portal | Provide a unified interface to search, view information, and initiate actions | Backstage |
| Software catalog | Describe software, owning teams, and relationships between entities | Component, API, System, Group |
| Platform automation | Execute technical operations following standardized workflows | CI/CD, Terraform, Kubernetes, internal APIs |
| Infrastructure/runtime | Host, deploy, and operate applications | Cloud, clusters, databases |
| Identity and access control | Authenticate users, authorize access, and enforce policies | SSO/OIDC, permission policies, target system permissions |
| Observability | Provide system status and operational evidence | Metrics, logs, traces, alerts |

For example, a "Create Spring Boot Service" button in Backstage can trigger a Software Template. The template invokes actions to create a repository, push starter code to Git, register the service in the Catalog, and trigger a pipeline; the Git/CI/CD systems and infrastructure tools carry out the respective tasks. Backstage **orchestrates the starting point and displays the results**, rather than replacing all underlying systems.

### Roles of the Three User Groups

| Group | How does Backstage help? | What are they still responsible for? |
| --- | --- | --- |
| Application developers | Find services, look up owners, read docs, use templates, follow links to pipelines or workloads | Designing, writing, testing, and operating their team's software |
| Platform engineering team | Provide "golden paths", integrate tools, define metadata, build plugins and templates | Maintaining the platform, technical standards, and self-service capabilities |
| SRE/DevOps/Security | Easily discover relationships between services, teams, deployments, dashboards, and procedures | Setting and enforcing policies in target tools, monitoring, and incident response |

A golden path might be: "Create a Java/Spring Boot service with a standard directory structure, testing pipeline, Dockerfile, deployment configuration, initial documentation, and ownership metadata." Backstage turns that path into a workflow that developers can initiate through a form.

## 3. Four Core Capabilities of Backstage

### 3.1. Software Catalog: Knowing What the Organization Owns

The **Software Catalog** manages records describing software assets and the relationships between them. Backstage calls each record an **entity**. Common kinds include:

| Kind | Meaning | Examples |
| --- | --- | --- |
| `Component` | A software unit that can be developed, deployed, or released | `payment-api`, web applications, libraries |
| `API` | An interface that a system provides or consumes | REST/OpenAPI, GraphQL, gRPC |
| `Resource` | Infrastructure resources related to software | Database, bucket, queue |
| `System` | A collection of components and resources serving a shared capability | `payment-platform` |
| `Domain` | A business domain grouping systems | `commerce` |
| `Group` / `User` | Organizational units and users | `team-payments`, employee accounts |
| `Template` | A template for creating new components via the Scaffolder | `spring-service-template` |

Common metadata includes name, description, labels/tags, type, lifecycle, owner, system, and links. Relationships such as "component belongs to system", "team owns component", and "component provides API" give discovery more context than a plain list of repositories.

Backstage typically ingests metadata from YAML files stored alongside source code and registered or discovered through Git integrations. The recommended filename is `catalog-info.yaml`. For example:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-api
  description: Payment processing service
  tags:
    - java
    - spring-boot
  annotations:
    backstage.io/techdocs-ref: dir:.
  links:
    - url: https://git.example.com/acme/payment-api
      title: Source repository
spec:
  type: service
  lifecycle: production
  owner: group:default/team-payments
  system: payment-platform
  providesApis:
    - api:default/payment-api
~~~

**Reading the example section by section:**

1. `apiVersion` and `kind` identify this as a Component entity following Backstage's format.
2. `metadata.name` is the component's identifier; `description`, `tags`, and `links` support search and link to related resources.
3. `spec.type: service` indicates that the software unit is a service; `lifecycle: production` describes its lifecycle stage. Allowed lifecycle/type values should follow consistent organizational conventions.
4. `spec.owner` points to the responsible team; `spec.system` links to the system; `providesApis` represents the API provided by the component.
5. The `backstage.io/techdocs-ref: dir:.` annotation lets TechDocs locate the documentation source, though appropriate configuration and documentation content are still required to render it.

For owner/system/API relationships to resolve completely, the corresponding entities must exist or be ingested into the Catalog. This metadata is used for **description and discovery**. For example, being listed as an owner in the Catalog does not automatically grant access permissions to a repository, cluster, or cloud account; those systems have their own authorization mechanisms.

Nor does the Catalog automatically know every resource running across all environments. Information quality depends on metadata sources, synchronization mechanisms, registration processes, and how development teams update records when systems change.

### 3.2. Software Templates: Creating Services via Self-Service Workflows

**Software Templates**, implemented via the **Scaffolder**, allow the platform team to provide forms for creating new software. Users enter details such as service name, owning team, repository location, or runtime type; Backstage executes a sequence of **actions** declared in the template.

A minimal template might start like this:

~~~yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: spring-service
  title: Create Spring Boot Service
  description: Scaffold source code following platform team standards
spec:
  owner: group:default/platform
  type: service
  parameters:
    - title: Service Information
      required:
        - name
      properties:
        name:
          title: Service Name
          type: string
  steps:
    - id: generate
      name: Generate skeleton
      action: fetch:template
      input:
        url: ./skeleton
        values:
          name: ${{ parameters.name }}
~~~

This is an **illustrative snippet** showing the template structure: an input form and an action that fetches a code skeleton. To turn it into a usable workflow, the organization must provide the `skeleton` directory, corresponding actions/integrations, and typically add repository publishing (`publish:*`), Catalog registration (`catalog:register`), along with permission policies and error handling.

The benefit of Software Templates is embedding conventions into the hands-on experience: repository naming, project structure, unit tests, standard dependencies, security checks, README, `catalog-info.yaml`, initial documentation, and pipelines can all be standardized at creation time. **A template only automates the steps that have been configured and authorized**; it does not guarantee that every environment or resource will automatically appear.

### 3.3. TechDocs: Documentation Living Alongside the Source Code Lifecycle

**TechDocs** provides a way to publish and read technical documentation using the *docs like code* model. Development teams write Markdown in their repository, manage changes through commits and pull requests just like code, and then a documentation build/publish process makes the content available in Backstage.

A repository might contain:

~~~text
payment-api/
├── catalog-info.yaml
├── mkdocs.yml
├── docs/
│   ├── index.md
│   ├── architecture.md
│   └── runbook.md
└── src/
~~~

- `catalog-info.yaml` declares the entity and references the TechDocs source.
- `mkdocs.yml` defines the documentation site configuration; the `docs/` directory holds Markdown content.
- A pipeline or mechanism configured by the organization builds and publishes the TechDocs site; Backstage renders the pages once the documentation source and storage are ready.

Users can navigate from a component in the Catalog to architecture docs, local setup guides, API contracts, and runbooks. This keeps source code, documentation, and change history reviewed within the same review process. However, **TechDocs does not write documentation automatically or guarantee it stays accurate**: owners and update processes are still needed whenever architecture or operations change.

### 3.4. Plugins: Extending the Portal with the Organization's Tools

Backstage has a plugin architecture to add screens and capabilities tailored to each organization. For example:

- A CI/CD plugin can display pipelines, builds, recent runs, or links to the CI tool.
- A Kubernetes plugin can show objects or workloads associated with a component when connections and metadata mappings are configured.
- An observability or incident management plugin can link to corresponding dashboards, alerts, or tickets.
- Internal plugins can present deployment history, compliance checks, resource requests, or specialized approval workflows.

Architecturally, a **frontend plugin** provides the browser experience; a **backend plugin** handles server-side APIs, integrations, and tasks. In the modern backend system, a **backend module** can extend a plugin via *extension points*, while **core services** provide shared capabilities such as configuration, logging, or database access.

The actual capabilities of each plugin depend on the installed version, configuration, and integrations. Installing a plugin's UI alone is not enough to view or modify external system data: endpoints, credentials, access permissions, and proper mappings are required.

## 4. Information Flow in Backstage

The following diagram illustrates the relationships at a conceptual level:

~~~mermaid
flowchart LR
    DEV["Developer"] --> UI["Backstage portal<br/>UI and frontend plugins"]
    UI --> BE["Backstage backend<br/>Catalog, Scaffolder, Auth, TechDocs, plugins"]
    BE --> GIT["Git/SCM<br/>Source code, metadata, docs"]
    BE --> AUTO["CI/CD and automation<br/>IaC, workflows, internal APIs"]
    BE --> OPS["Operational systems<br/>Kubernetes, logs, metrics, incidents"]
    BE --> IAM["SSO/Identity provider<br/>Identity and tokens"]
    AUTO --> RUN["Infrastructure/runtime<br/>Cloud, clusters, resources"]
~~~

Backstage can read data from Git and other systems, trigger Scaffolder tasks, or display results via plugins. Not all connections in the diagram are available out of the box after installation; the platform team decides which integrations are needed, how authentication works, how data is refreshed, and who owns the operations of each component.

A practical example with the `payment-api` service:

1. **Discover:** A developer searches for `payment-api` in the Catalog and learns that it belongs to `payment-platform`, is owned by `team-payments`, and has related APIs.
2. **Find knowledge:** From the component page, they open TechDocs to read the architecture and runbook, or follow the link to the repository.
3. **Check operations:** If integrated, the component page displays or links to pipelines, dashboards, and related Kubernetes workloads.
4. **Create a new component:** When `refund-api` is needed, the team selects the Spring Boot Software Template and enters the name and owning team.
5. **Execute:** The Scaffolder invokes installed actions to generate the skeleton, push the repository to Git, trigger required workflows, and register metadata in the Catalog.
6. **Continue the lifecycle:** The development team updates code, documentation, and metadata in Git; CI/CD, runtime, and operational systems update status according to their own responsibilities.

The key point is that users interact through an easily discoverable workflow while the platform team maintains specialized tools for building, deploying, configuring, and observing.

## 5. What Value Does Backstage Bring to Platform Engineering?

### 5.1. Reducing Discovery Time and Onboarding New Engineers

A new hire can start from the Catalog to see what parts the system consists of, which team owns each part, and where code and documentation live, instead of relying on word of mouth. This is especially valuable when multiple teams build a single product or when a microservices architecture changes frequently.

### 5.2. Turning Standards into a "Convenient Path"

Simply publishing a document saying "create services properly" is rarely enough. When the starter template already includes tests, CI, metadata, documentation layout, and security hooks, developers follow standards more easily because common setup work is automated. The platform team can update the golden path as organizational needs evolve.

### 5.3. Reinforcing Ownership Accountability

The `spec.owner` field, Group/User relationships, and runbook links help answer who is responsible for a component. This lays the groundwork for catalog quality management, handover processes, incident response, and architectural improvement initiatives. However, owner metadata is only valuable when updated and verified through real processes.

### 5.4. Providing a Unified Interface While Keeping Specialized Tools

Backstage can place context from source control, CI/CD, Kubernetes, and monitoring alongside service information. Development teams do not need to memorize the location of every dashboard. Operations teams can still use specialized tools for deep investigation, deployment execution, or incident resolution.

### 5.5. Laying a Foundation to Expand Self-Service Capabilities

Once a reliable Catalog and project templates are in place, an organization can expand into controlled workflows: requesting a database, creating a test environment, requesting access permissions, registering APIs, or running compliance checks. For each workflow, execution APIs, authorization, expiration/TTL, approval responsibilities, and failure handling must be clearly defined.

## 6. Identity, Authorization, and Secure Operations

A developer portal can connect to many sensitive systems, so convenience must go hand in hand with access control. Three concepts must be distinguished:

- **Authentication:** Verifying who is logging in; Backstage can integrate with an identity provider and configure a sign-in resolver to map external identities to User entities in Backstage.
- **Authorization:** Deciding who can view or invoke which features in Backstage, via the permission framework/policies and plugin support.
- **Target system permissions:** Repositories, CI/CD, Kubernetes, cloud, and secret stores still require their own authentication and authorization; a permission shown in Backstage does not automatically translate into permissions in those systems.

In particular, `spec.owner` in the Catalog describes ownership responsibility; **this field alone should never be used as sufficient proof to allow sensitive operations**. Actions such as creating a repository or accessing secrets must pass through controlled policies and credentials at every relevant execution point.

Key design decisions when bringing the portal to production:

| Topic | Implementation Approach |
| --- | --- |
| Sign-in | Connect an appropriate SSO/OIDC provider; configure sign-in resolvers accurately, avoiding treating local guest sign-in as a production solution |
| Authorization | Define roles, policies, Scaffolder action scopes, and permissions for each plugin/API |
| Secrets and integrations | Store credentials in a proper secrets manager, apply least privilege, and never place tokens in code or logs |
| Network connectivity | Use HTTPS, restrict endpoints and sources accessible by the backend, and control egress and proxies |
| Data and documentation | Choose a database and TechDocs storage suitable for production; set up backups, recovery, and sync schedules |
| Operations | Monitor login failures, backend health, template tasks, external connections, metadata freshness, and dependency/plugin updates |
| Change management | Review templates and plugins before shared rollout; test actions that affect real resources |

A Software Template may be invoked by many people and authorized to perform multiple external tasks. Input must be validated, allowed actions restricted, secrets kept out of variables/outputs, and compensating actions considered when resource creation fails midway. External tools must authenticate and authorize requests according to their corresponding policies.

## 7. When Backstage Fits and Misconceptions to Avoid

Backstage is typically a good fit when an organization has many repositories/services, multiple owning teams, fragmented DevOps tooling, and a need to standardize the developer experience. For teams with only a few services and simple workflows, the cost of maintaining a portal, plugin integrations, and metadata may outweigh the initial benefits; it is better to start with a specific problem rather than rolling out every feature at once.

| Common Misconception | Accurate Understanding |
| --- | --- |
| "Installing Backstage automatically gives us a complete system inventory." | The Catalog needs metadata sources, entity providers/registration, and proper sync workflows. |
| "Having an owner field means authorization is already handled." | Owner is responsibility metadata; authorization requires policies and checks in execution systems. |
| "Clicking create service means Backstage provisions cloud resources by itself." | Templates must invoke configured actions/integrations; external platforms perform the actual provisioning. |
| "Having TechDocs means documentation stays up to date." | Content, review workflows, build/publish pipelines, and maintenance responsibility are still up to the owning teams. |
| "Every plugin has permissions and data right after installation." | Plugins need configuration, connectivity, authentication, authorization, and often metadata to map resources. |
| "Backstage replaces Git, CI/CD, Kubernetes, and monitoring." | Backstage connects them in one experience; specialized tools still perform their core functions. |

A portal's success depends simultaneously on **usability**, **trustworthy metadata**, **safe automation**, and **actual team adoption**. A Catalog with many entries but missing owners, broken links, or stale documentation erodes trust in the portal.

## 8. How to Start Implementing in an Organization

A small, verifiable roadmap is usually more effective than trying to integrate every tool from the start:

1. **Pick a priority scenario:** For example, "a new engineer finds a service's owner and documentation within minutes" or "create a consistent Spring Boot service."
2. **Standardize metadata:** Agree on naming conventions, owner, system, type, lifecycle, and documentation paths; register a sample set of components in the Catalog.
3. **Build the first golden path:** A Software Template with starter code, unit tests, pipeline, `catalog-info.yaml`, and basic TechDocs.
4. **Integrate just enough:** Start with Git and one pipeline or observability plugin that delivers clear value to a pilot group.
5. **Complete controls:** Set up real authentication, authorization, credential management, action auditing, and plugin/template update procedures before scaling out.
6. **Measure and adjust:** Gather user feedback, fix error-prone steps, and then expand to other teams and service types.

Metrics you can track include the percentage of components with a valid owner, percentage with maintained documentation, time to scaffold a service from a template, number of failed template runs, Catalog registration coverage, monthly usage, and time for new hires to find needed information. These are **suggested metrics** to be selected based on the organization's actual goals; entity or plugin counts alone do not reflect experience quality.

### Guided Practice Exercise

Suppose your team is building a payment platform consisting of `payment-api`, `refund-api`, and a PostgreSQL database. Sketch out:

1. The Component, System, Resource, API, and Group entities needed; specify owner, system, and dependency relationships among them.
2. A `catalog-info.yaml` for `payment-api` with `spec.owner`, `spec.lifecycle`, `spec.system`, and an appropriate TechDocs link.
3. The fields a "Create Spring Boot Service" template should ask for, the actions to integrate, and where permissions must be checked.
4. Minimum technical documentation: overview, how to run locally, API contract, and runbook.
5. Two measurable outcomes to confirm the portal genuinely helps the development team work faster or find information more easily.

**Expected outcome:** Learners can explain what Backstage is, distinguish Catalog – Software Templates – TechDocs – plugins, describe how Backstage coordinates with DevOps tools, and identify security/operational responsibilities when bringing a developer portal to production.

## References

- [Backstage – What is Backstage?](https://backstage.io/docs/overview/what-is-backstage/)
- [Backstage – Technical overview](https://backstage.io/docs/overview/technical-overview/)
- [Backstage – Software Catalog](https://backstage.io/docs/features/software-catalog/)
- [Backstage – Catalog entity descriptor format](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Backstage – Software Templates](https://backstage.io/docs/features/software-templates/) and [Writing Templates](https://backstage.io/docs/features/software-templates/writing-templates/)
- [Backstage – TechDocs](https://backstage.io/docs/features/techdocs/)
- [Backstage – Backend System](https://backstage.io/docs/backend-system/)
- [Backstage – Sign-in identities and resolvers](https://backstage.io/docs/auth/identity-resolver/)
