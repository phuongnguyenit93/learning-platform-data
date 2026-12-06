# The Role of the Catalog in Discovering and Describing Software

## 1. Why Does a Developer Portal Need a Software Catalog?

In a software development organization, information about systems is often scattered across multiple places: source code in Git, APIs in specification repositories, resources in the cloud, responsible teams in identity systems, documentation in repositories, and deployment status in CI/CD tools and Kubernetes. When an engineer wants to find out "which team owns the payment service?", "which APIs does checkout use?", or "where is the operational documentation for this service?", they have to manually piece together information from multiple systems.

**Backstage's Software Catalog** solves this discovery problem by building a unified directory of software entities and the relationships between them. The Catalog helps teams search, understand context, and navigate directly to the right source code, APIs, documentation, owners, and related systems within the developer portal.

For the **DEVOPS_BACKSTAGE** module, the Catalog is the foundation for a self-service experience: ownership metadata identifies the responsible team; Software Templates can generate entity metadata when scaffolding a service; TechDocs attaches documentation to an entity; and DevOps plugins can display CI/CD, Kubernetes, or cloud information under the same entity identifier.

After this lesson, you will be able to:

- Explain the role of the Catalog in creating a searchable software inventory.
- Distinguish between **entity**, **kind**, **metadata**, **spec**, **entity reference**, and **relation**.
- Describe how the Catalog ingests, processes, stores, and serves metadata.
- Organize relationships among Domain, System, Component, API, Resource, Group, and User.
- Write a `catalog-info.yaml` with appropriate owner, tags, annotations, and relations.
- Use the Catalog to find software, identify owners, and trace dependencies.

## 2. The Catalog Is the Organization's Software Map

### 2.1. What Does the Catalog Describe?

The Catalog stores and provides discovery for **metadata about software**. An entity can represent a service, library, API, database, business system, domain, or owning group. Entities link together to form a map of software assets.

For example, in an e-commerce platform:

- Domain `commerce` describes the commercial business scope.
- System `checkout` represents the system that handles the checkout process.
- Component `payments-api` is the service that implements part of the business logic.
- API `payments-api` describes the communication contract provided by the component.
- Resource `payments-db` describes the database used by the service.
- Group `payments` is the team responsible for operating the service.

Users can start from one entity and navigate to related entities. When opening `payments-api`, they can see the owner, system, APIs, dependencies, and documentation; when opening Group `payments`, they can find the services managed by that team.

### 2.2. What Questions Does the Catalog Answer?

| Need | How the Catalog Helps |
| --- | --- |
| Find a service by name, type, or tag | Search and filter Components |
| Know which team is responsible | Owner field and ownership relations |
| Understand which system a service belongs to | Component → System → Domain relations |
| Find an API contract | API entity kind, provides/consumes API links |
| Know which resources a service depends on | Resource entity kind and dependency relations |
| Open a repository or documentation | metadata.annotations, metadata.links, and corresponding plugins |
| Discover services managed by a team | Group entity and owner filter |

The Catalog provides **context and navigation entry points**. It does not replace Git, CI/CD systems, Kubernetes, cloud providers, or operational databases. For example, a Resource entity can describe a PostgreSQL instance and link to its dashboard; the Catalog does not become the place to execute queries or measure database health.

### 2.3. The Catalog Is More Than a List Table

A simple inventory table usually only contains service names and repository URLs. The Catalog also provides:

- **Standard identifiers:** entities have a kind, namespace, and name.
- **Structured metadata:** descriptions, tags, annotations, links, owner, and kind-specific attributes.
- **Relationships:** which system a service belongs to, which APIs it provides, and which resources it depends on.
- **Metadata sources:** repositories, location configurations, or integrated providers.
- **APIs and UI:** the Catalog plugin allows querying, filtering, viewing details, and traversing relationships.

As a result, the Catalog becomes an explorable metadata graph rather than just a page of links.

## 3. The Entity Model: The Basic Unit of the Catalog

### 3.1. Entity Descriptor

A Backstage entity is described in YAML or JSON. Its structure typically includes the following sections:

| Field | Role | Example |
| --- | --- | --- |
| apiVersion | Schema version of the entity descriptor | backstage.io/v1alpha1 |
| kind | Entity type | Component, API, Resource, System, Group |
| metadata | Identifier and common metadata | name, namespace, description, tags, annotations, links |
| spec | Business attributes specific to each kind | type, owner, lifecycle, system, dependsOn |

Concise example:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  description: Payment processing API
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
```

Here, metadata.name identifies the entity name; kind indicates this is a Component; and spec describes the component as a production service owned by the payments group.

metadata is shared across many kinds. spec depends on the entity kind, so the structure of a Component differs from that of an API or Group. When creating a new entity, follow the descriptor format for the corresponding kind and the metadata conventions agreed upon by the organization.

### 3.2. Entity Reference: Unambiguous Identification

An entity is typically referenced using the structure:

```text
<kind>:<namespace>/<name>
```

Examples:

| Entity reference | Meaning |
| --- | --- |
| component:default/payments-api | Component named payments-api in the default namespace |
| api:default/payments-api | An API with the same name but a different kind |
| resource:default/payments-db | Database Resource payments-db |
| group:default/payments | Group payments |
| system:default/checkout | System checkout |
| domain:default/commerce | Domain commerce |

If metadata.namespace is omitted, the Catalog usually uses the default namespace `default`. In relationship metadata, short references can be used when the default namespace applies, but **using full references** makes documentation clearer and avoids confusion when an organization has multiple namespaces.

Two entities with the same name but different kinds are distinct identifiers. For instance, Component payments-api and API payments-api can coexist: one entity describes the deployable application, while the other describes the communication contract.

### 3.3. Common Kinds

| Kind | Description | Question It Helps Answer |
| --- | --- | --- |
| **Domain** | Groups systems by major business area | What business domains does the organization have? |
| **System** | A collection of components and resources working together to deliver a capability | What parts make up the checkout system? |
| **Component** | A deployable or manageable unit of software such as a service, website, library, or job | Which services exist? |
| **API** | A communication contract provided or consumed by a system | What schema and owner does the API have? |
| **Resource** | Infrastructure or dependency such as a database, bucket, or queue | Which resources does a service depend on? |
| **Group** | A team or user group within the organization | Which team owns a component? |
| **User** | A user identity described in the Catalog | Who are the team members? |
| **Location** | A location containing entity descriptors or a registration source | Where does the Catalog fetch metadata from? |
| **Template** | A software creation template, usually related to Scaffolder | Which templates can be used to create a new service? |

Not every organization needs to declare all kinds right from the start. Begin with the entity types that answer practical discovery needs—typically Component, API, Resource, System, Group, and User—and then expand to Domain or Template once an appropriate governance model is in place.

## 4. Owner and Relations: What Creates Context

### 4.1. Ownership Metadata

The spec.owner field indicates the User or Group responsible for the entity. Example:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
```

Owner lets users answer the question "Who is responsible for this service?". The Catalog processes the reference to create an ownedBy relation from the Component to the Group and the inverse ownerOf relation from the Group to the Component.

The referenced Group entity must exist and be resolvable by the Catalog. If group:default/payments has not been ingested or the reference name is incorrect, ownership relations will not be formed as expected. Therefore, ownership metadata is only useful when the organizational model (Group/User) is also loaded into the Catalog.

**Owner metadata does not automatically grant access permissions.** spec.owner describes ownership responsibility; who is allowed to read entities, execute tasks, or call APIs still depends on authentication, permission policies, and backend configuration.

### 4.2. Relations Between Entities

Some common relations:

| Relation | Meaning | Example |
| --- | --- | --- |
| ownedBy / ownerOf | The entity is the responsibility of a User or Group | Component is owned by Group payments |
| partOf / hasPart | A part belongs to a System or Domain | Component belongs to System checkout |
| dependsOn / dependencyOf | One entity depends on another entity | Component depends on database Resource |
| providesApi / apiProvidedBy | A Component provides an API | payments-api is provided by the payment service |
| consumesApi / apiConsumedBy | A Component consumes an API | checkout-web calls the payment API |

Relations are typically generated by the Catalog from attributes in spec through processing. Entity authors declare the references; the Catalog processes them and displays the corresponding relations.

Example relations:

```mermaid
flowchart TB
    D["Domain: commerce"]
    S["System: checkout"]
    C["Component: payments-api"]
    A["API: payments-api"]
    R["Resource: payments-db"]
    G["Group: payments"]

    S -->|"partOf"| D
    C -->|"partOf"| S
    C -->|"ownedBy"| G
    C -->|"providesApi"| A
    C -->|"dependsOn"| R
```

The corresponding inverse relations are hasPart, ownerOf, apiProvidedBy, and dependencyOf. When reading in the UI, check the direction of the relation and the target entity; a component providing an API is different from a component consuming an API.

## 5. Example: Describing a Payment System

Suppose an organization has Domain commerce, System checkout, Component payments-api, API payments-api, Resource payments-db, and Group payments. These entities can be described individually using YAML files in repositories.

### 5.1. Domain and System

```yaml
# commerce-domain.yaml
apiVersion: backstage.io/v1alpha1
kind: Domain
metadata:
  name: commerce
  description: Commercial business capabilities
spec:
  owner: group:default/engineering
```

```yaml
# checkout-system.yaml
apiVersion: backstage.io/v1alpha1
kind: System
metadata:
  name: checkout
  description: System handling the checkout workflow
spec:
  domain: domain:default/commerce
  owner: group:default/payments
```

A Domain groups systems by business scope; a System groups components, APIs, and resources related to a specific capability. spec.domain links the System to the Domain, while spec.owner specifies the responsible team.

### 5.2. Owning Group

```yaml
# payments-group.yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: payments
  description: Team developing and operating the payment service
spec:
  type: team
  profile:
    displayName: Payments Team
    email: payments@example.com
  parent: group:default/engineering
  children: []
  members:
    - user:default/linh
```

In this example, Group payments has one member linh and has Group engineering as its parent. For membership relations to resolve, the User entity user:default/linh and the parent Group must also exist in the Catalog. The email in the example is an illustrative address; use approved organizational data in a real environment.

### 5.3. Component

```yaml
# catalog-info.yaml in the payments-api repository
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  description: Payment processing API
  tags:
    - java
    - payments
    - backend
  annotations:
    github.com/project-slug: acme/payments-api
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  system: system:default/checkout
  providesApis:
    - api:default/payments-api
  dependsOn:
    - resource:default/payments-db
```

Explanation:

- type categorizes the component, such as service, website, library, or worker.
- lifecycle describes the lifecycle stage per organizational convention, such as experimental, production, or deprecated.
- owner links to the owning Group.
- system links the component to System checkout.
- providesApis declares the APIs provided by the component.
- dependsOn describes the dependency on the database Resource.
- tags support classification and filtering.
- annotations provide metadata for other plugins to integrate with the repository and TechDocs.

The annotation github.com/project-slug is meaningful to the corresponding GitHub integration/plugin; the TechDocs annotation links the entity to the documentation location according to TechDocs configuration. Annotations are key/value strings following conventions, not arbitrary fields that the Catalog automatically turns into actions.

### 5.4. API

```yaml
# payments-api-definition.yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payments-api
  description: HTTP contract of the payment service
spec:
  type: openapi
  lifecycle: production
  owner: group:default/payments
  system: system:default/checkout
  definition: |
    openapi: 3.0.3
    info:
      title: Payments API
      version: 1.0.0
    paths:
      /payments:
        post:
          summary: Create a payment request
          responses:
            '200':
              description: Request accepted
```

The API entity describes the contract and governance details of the API. The definition content in the example is shortened to illustrate the structure; in practice, replace it with a complete, valid OpenAPI document. The API entity is linked by the component via providesApis, allowing users to navigate from the service to the contract it provides.

### 5.5. Resource

```yaml
# payments-db.yaml
apiVersion: backstage.io/v1alpha1
kind: Resource
metadata:
  name: payments-db
  description: PostgreSQL storing payment transactions
spec:
  type: database
  owner: group:default/payments
  system: system:default/checkout
```

A Resource describes an infrastructure dependency meaningful to the software. The Catalog can store links to dashboards, runbooks, or admin pages via metadata.links/annotations. Actual connection details, passwords, and credentials should not be placed in entity descriptors.

In this example, each descriptor is placed in a separate file. The Catalog must ingest each file via an appropriate location or discover them using a provider; registering only the Component's catalog-info.yaml file does not automatically ingest the other Domain, System, Group, API, and Resource files. If using a single source containing multiple entities, multiple YAML documents can be placed in the same source in a format supported by the location/provider.

## 6. How Does Metadata Reach the Catalog?

The Catalog needs to know **which sources contain entity descriptors**. There are two broad approaches:

### 6.1. Catalog Location

A location points to where entity descriptors live. For experimentation or a small number of repositories, URLs can be declared in configuration:

```yaml
catalog:
  locations:
    - type: url
      target: https://raw.githubusercontent.com/acme/payments-api/main/catalog-info.yaml
      rules:
        - allow: [Component, API, Resource]
```

The example path is the raw URL of a YAML file in Git. Location configuration allows the Catalog to start ingesting entities at the specified target. Depending on the location type and integration, the Catalog can support various source formats.

Another common approach is for developers to open the Catalog page and use the **Register Existing Component** flow to register the location containing catalog-info.yaml. This flow brings a repository or descriptor into the Catalog; it does not automatically prove that all metadata in the file is accurate.

### 6.2. Entity Provider

When the number of repositories is large or metadata needs to be synced from an SCM/CMDB organization, an **entity provider** from the corresponding integration/plugin can be used. The provider discovers sources based on configuration, then detects and updates entities in the Catalog. For example, a provider can sync repositories and organizational information from Git hosting.

General selection guide:

| Approach | Best Suited When | What Needs Management |
| --- | --- | --- |
| Static location in config | Demos, POCs, a few fixed sources | Updating URLs, access permissions, and location lifecycle |
| Registering from UI | Repository onboarding or experimentation | Registrants, registration permissions, and metadata consistency |
| Entity provider | Many repositories or centrally managed org sources | Credentials, sync schedules, discovery scope, and handling deleted entities |

In an enterprise environment, it is important to clearly define the **authoritative source** for each group of metadata. For example, the repository can be the source of truth for service descriptions and annotations; the identity system for User/Group; and infrastructure integrations for certain Resources. Avoid letting multiple sources overwrite the same attribute without precedence rules.

## 7. Entity Processing Pipeline

The Catalog does not just read YAML and display it verbatim on a page. Entities pass through a processing pipeline to be validated, normalized, and have relationships built.

```mermaid
flowchart LR
    SRC["Git / URL location / Entity Provider"]
    ING["Ingestion"]
    PROC["Entity processors<br/>Validate, normalize,<br/>resolve references"]
    ST["Stitching<br/>Build relations"]
    DB[("Catalog database")]
    API["Catalog backend API"]
    UI["Catalog frontend / Search"]

    SRC --> ING --> PROC --> ST --> DB --> API --> UI
```

Main steps:

1. **Discovery and ingestion:** The Catalog receives entities from locations or providers. A source can contain one or more descriptors.
2. **Processing:** Processors inspect and process the entity; they may normalize information, read annotations, or resolve references depending on the processor type.
3. **Validation:** The descriptor must have a valid structure and comply with configured rules. Invalid entities may be rejected or produce processing errors.
4. **Stitching:** The Catalog builds relations between entities based on references and processors.
5. **Persistence:** Processed entity states are stored in the Catalog database to serve queries.
6. **Serving:** The Catalog backend provides APIs; the frontend and plugins use those APIs for searching and rendering.

Syncing and processing do not necessarily run synchronously with page loads. Therefore, after committing metadata, wait for the next refresh/processing cycle or trigger a refresh according to configured capabilities. When an entity does not appear yet, check the ingestion source and processing status before concluding the frontend is broken.

## 8. Searching and Discovering Software

### 8.1. Searching in the Catalog

The Catalog frontend allows users to discover entities by keywords and attributes such as:

- **Kind:** view only Component, API, Resource, or System.
- **Owner:** find entities owned by a Group/User.
- **Lifecycle:** filter by stage such as experimental or production.
- **Tags:** search by technology, domain, or purpose.
- **Namespace:** distinguish entities with the same name across different scopes.

For example, if an engineer wants to find components owned by the payments team, they can select kind Component and filter by owner. Consistent tagging (java, payments, backend) also helps users search by capability or technology.

### 8.2. Querying the Catalog API

The Catalog backend provides APIs for plugins or external tools to query entities. Example:

```http
GET /api/catalog/entities?filter=kind=component
GET /api/catalog/entities?filter=kind=component&filter=spec.owner=group:default/payments
```

The first request retrieves Components; the second narrows down by owner. These are examples of filtering by entity attributes; exact syntax and filtering capabilities should be checked against your Catalog API version and actual data. Clients can use Backstage's Catalog API client to avoid manually constructing URLs and handling responses.

### 8.3. Catalog Search vs. Search Plugin

Distinguish between the two scopes:

- **Catalog** is the structured data source for entities and relations. Users filter by kind, owner, lifecycle, and tag, and open entity details.
- **Search plugin** provides a broader search experience across many content types in the portal. It can combine Catalog content with documentation or data indexed by other plugins.

Therefore, when the request is "find all services owned by team A", Catalog filters are appropriate because owner is a structured attribute. When the request is "find documentation guides mentioning the payment workflow", portal-wide search may be more suitable.

## 9. How the Catalog Connects Other Backstage Experiences

The Catalog becomes more useful when other features share the same entity references and metadata.

| Component | How It Uses the Catalog |
| --- | --- |
| **Software Templates / Scaffolder** | Templates creating new repositories can generate catalog-info.yaml with standard name, owner, system, tags, and annotations |
| **TechDocs** | Entities link to documentation via annotations; the TechDocs frontend opens docs by entity |
| **CI/CD plugins** | Use entities and annotation/repository mappings to display pipelines or builds |
| **Kubernetes plugin** | Links components to workloads/clusters based on annotations and plugin configuration |
| **Search** | Indexes entities or combines Catalog results with other sources |
| **Ownership workflows** | Navigate from owner to responsible team, component list, and related documentation |

For example, a Software Template can prompt the creator to choose an owner from a list of Groups, then generate a descriptor:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: ${{ parameters.name }}
spec:
  type: service
  lifecycle: experimental
  owner: ${{ parameters.owner }}
```

This illustrates Scaffolder template parameter syntax; in an actual template, values must be declared in the schema and validated before rendering. After creating the repository, the workflow needs to register the descriptor into a Catalog source so the new entity is ingested. From there, the team can continue adding TechDocs documentation and DevOps tool integrations.

## 10. Metadata Quality and Catalog Governance

A large Catalog is only useful when entities contain accurate, traceable, and up-to-date information. Organizations should align on the following conventions:

### 10.1. Required or Recommended Conventions

- Every production component should have name, description, type, lifecycle, and owner.
- owner must reference an ingested User or Group.
- Declare system and domain when the entity genuinely belongs to a modeled system/business domain.
- Use dependsOn, providesApis, and consumesApis when relationships are meaningful and have corresponding target entities.
- Tags should follow a shared vocabulary, avoiding variants like payments, payment, and pay.
- Annotations should only be used for meaningful integrations; document how plugins consume those annotations.
- Never place tokens, passwords, private keys, or sensitive data in descriptors, annotations, or links.

### 10.2. Data Sources and Management Permissions

Define who has permission to modify metadata, how reviews are conducted, and how syncing works. A common model is managing component metadata alongside source code via pull requests; Group/User comes from the identity system; providers sync repositories and teams; and the Catalog processes and displays aggregated data.

There should be a process to detect entities missing an owner, invalid references, deleted repositories with lingering entities, or annotations pointing to nonexistent documentation. Catalog processing errors and provider logs are the starting points for investigation.

### 10.3. Ownership Is Not Authorization

spec.owner serves responsibility discovery and entity linking. It does not grant permission to write to repositories, run deployments, read secrets, or execute Scaffolder tasks. To control actions, configure authentication, permission frameworks/policies, and permissions in the target systems themselves.

For example, a user may view the entity payments-api and see that Group payments is the owner, but running a repository-creation template or viewing sensitive dashboards must still follow the permissions granted to that user.

## 11. Common Issues When Using the Catalog

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Entity does not appear | Location not registered / provider hasn't discovered the repository | Check locations, provider logs, and YAML source |
| Entity shows a processing error | Malformed YAML, missing fields, or rejected by processor | View the entity's processing status/error |
| Owner is missing or has no relation | Group/User does not exist or reference is wrong | Check spec.owner, namespace, and Group/User entity |
| Entity appears but does not belong to a System | Wrong spec.system or System not ingested yet | Check System reference and partOf relation |
| API not visible from Component page | Wrong providesApis or API entity does not exist yet | Check API entity and entity reference |
| Tag search returns no results | Inconsistent tags or wrong filter | Check metadata.tags and filter conditions |
| Repository link does not work | Wrong annotation or unconfigured plugin integration | Check annotations and SCM integration |
| TechDocs does not display | Incorrect annotation/TechDocs artifact/build | Check backstage.io/techdocs-ref, pipeline, and publisher |
| Stale metadata after commit | Refresh hasn't run or provider hasn't synced | Check refresh schedule, provider, and processing timestamp |
| User sees entity but cannot perform action | Confusing ownership with execution permissions | Check permission policy and target system permissions |

When investigating, follow this order: **descriptor source → ingestion/provider → processing errors → relations/references → Catalog API → frontend**. This helps pinpoint whether the issue lies in the data, the pipeline, or the UI.

## 12. Hands-On Exercise: Building a Catalog for the Checkout System

### Context

A platform team wants developers to be able to find the payment service, identify the responsible team, view the API contract, locate dependent databases, and open technical documentation.

### Steps

1. **Create organizational entities:** declare Group payments and member Users. Ensure these entities are ingested into the Catalog.
2. **Create the business model:** declare Domain commerce and System checkout, setting appropriate owners.
3. **Describe the service:** add catalog-info.yaml for Component payments-api, including description, type, lifecycle, owner, system, tags, and annotations.
4. **Describe the API:** declare the API entity and link it using providesApis.
5. **Describe the database:** declare Resource payments-db, then link it using dependsOn.
6. **Register the sources:** use the Register Existing Component flow or configure an appropriate location/provider.
7. **Verify the entity:** open the Catalog page, search for payments-api, and inspect owner, System, API, Resource, and relations.
8. **Test querying:** filter Components by owner group:default/payments and verify the results.
9. **Extend the experience:** add a TechDocs annotation, then try a template that creates a new component with an owner selected from Groups.

### Completion Criteria

- Component, API, Resource, System, Domain, and Group have valid entity references.
- The Component page displays the expected owner and relationships.
- Services can be found by name, kind, owner, or tag.
- Repository and documentation open via their corresponding annotations/links.
- Learners can explain where data originates and how the Catalog processes it.
- No secrets or credentials exist in metadata.

### Self-Check Questions

1. Why must spec.owner reference an existing Group/User entity?
2. Are a Component and an API with the same name the same entity? Why or why not?
3. Which two types of relationships do dependsOn and providesApis describe?
4. After committing catalog-info.yaml, why might the entity not appear immediately?
5. How does the Catalog differ from the Search plugin in data scope and querying?
6. Why cannot owner metadata replace a permission policy?

## 13. Principles for Using the Catalog Effectively

- Treat the Catalog as a **relational metadata inventory** for discovering software and ownership responsibilities.
- Standardize entity references, owners, tags, and key relationships so search results are meaningful.
- Keep descriptors in authoritative sources and automate synchronization as repository count grows.
- Use Component, API, Resource, System, Domain, Group, and User with their proper semantics.
- Connect the Catalog with Scaffolder, TechDocs, and DevOps plugins so users can move from discovery to action.
- Monitor processing errors and metadata quality; keep owners and links updated when repositories or organizations change.
- Use the permission framework for protected actions and data; do not treat owner as an authorization mechanism.

## References

- [Backstage — Software Catalog](https://backstage.io/docs/features/software-catalog/): overview of Catalog features and model.
- [Backstage — System Model](https://backstage.io/docs/features/software-catalog/system-model/): entity kinds and relationships between entities.
- [Backstage — Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/): YAML/JSON structure of entity descriptors.
- [Backstage — Catalog Architecture](https://backstage.io/docs/features/software-catalog/architecture/): ingestion, processing, and how the Catalog works.
- [Backstage — Catalog Configuration](https://backstage.io/docs/features/software-catalog/configuration/): configuring locations, providers, and Catalog rules.
- [Backstage — Search](https://backstage.io/docs/features/search/): searching content within the developer portal.
