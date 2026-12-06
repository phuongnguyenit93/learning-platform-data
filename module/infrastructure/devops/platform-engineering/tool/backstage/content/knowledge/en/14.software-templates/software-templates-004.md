# Declaring Owner, Type, Description, and Usage Guidelines

## Lesson Objectives

After completing this lesson, you will be able to:

- Explain the `metadata` and `spec` structure of a Software Template in Backstage.
- Declare `owner` to identify the team responsible for maintaining the template.
- Choose a `type` consistent with the kind of Component the template creates.
- Write `title`, `description`, and `tags` that help developers find the right template.
- Write usage guidelines directly inside the steps and input fields of the Scaffolder form.
- Distinguish the template's owner from the owner selected by the user for the new Component.
- Verify the template from the Create UI, Template Editor, and dry-run workflow.

## 1. A Software Template Is an Entity in the Catalog

A Software Template defines the automation for creating software. A template can fetch skeleton source code, prompt users for inputs, substitute variables, execute actions such as creating a repository and configuring resources, and register a Component in the Software Catalog.

In Backstage, templates are stored as entities of kind `Template`. Users browse and run Catalog-ingested templates on the **Create** page, typically at `/create`. A template contains two groups of content:

- **Metadata:** describes what the template is, who is responsible for it, what category it belongs to, and which keywords locate it.
- **Spec:** defines the owner, type, input form (`parameters`), automation steps (`steps`), and returned results (`output`).

Good metadata helps developers decide whether to use a template. Instructions inside the form help them supply valid data. The steps transform that data into an operable repository or Component.

```mermaid
flowchart TD
    A[Template YAML] --> B[Software Catalog ingest]
    B --> C[Template entity in Catalog]
    C --> D[Create page / select template]
    D --> E[Display title, description, owner, type, tags]
    E --> F[Parameters form and guidelines]
    F --> G[Review information]
    G --> H[Scaffolder runs steps]
    H --> I[Create repository / resources]
    I --> J[Register Component]
    J --> K[Output links]
```

### 1.1. Choosing the Right API Version

Modern Template YAML uses Scaffolder's API version:

```yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
```

Do not confuse `scaffolder.backstage.io/v1beta3` with the API version commonly used for Components such as `backstage.io/v1alpha1`. A Template is an entity kind with its own schema; when a template generates a Component, the Component's `catalog-info.yaml` uses the Component API version.

Example:

```yaml
# template.yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
```

```yaml
# generated catalog-info.yaml for Component
apiVersion: backstage.io/v1alpha1
kind: Component
```

## 2. Declaring the Template Owner

### 2.1. The Owner Responsible for Maintaining the Template

`spec.owner` identifies the individual or group ultimately accountable for the template. This is who developers contact when a template fails, needs new features, or requires changes to the software creation workflow.

In an organization, the owner is typically a Group such as Platform Engineering, Developer Experience, or a language/framework governance team. Example:

```yaml
spec:
  owner: group:default/platform-engineering
```

A User entity can be used if an individual is genuinely the sole maintainer:

```yaml
spec:
  owner: user:default/jane-doe
```

Use full entity references formatted as `kind:namespace/name` to avoid ambiguity. Short forms such as `platform-engineering` are usually defaulted to a Group in the `default` namespace, but full references make the intended owner explicit to reviewers.

When the Catalog processes `spec.owner`, it creates an `ownedBy` relation from the Template to the owner and an inverse `ownerOf` relation. As a result, users can trace the responsible team directly from the Catalog page.

Current descriptor documentation lists `spec.owner` as optional in summary tables while the semantic description calls for it. For organizational templates, always declare `owner` so operational accountability is clear.

### 2.2. Template Owner Differs from New Component Owner

This is the most common source of confusion when authoring Software Templates:

| Field | Meaning | Who Decides? |
| --- | --- | --- |
| `spec.owner` of the Template | Team maintaining the template and supporting its users. | Template governance team. |
| `parameters.properties.owner` | Owner of the Component the user is about to create. | Template user selects in the form. |
| `spec.owner` in generated `catalog-info.yaml` | Official owner of the new Component. | Value transferred by the template from parameter to skeleton. |

For instance, Platform Engineering may maintain a template for creating Spring Boot services. When running the template, the Payments team selects `group:default/team-payments` as the owner of the new service. The Template remains owned by Platform Engineering; the created Component belongs to Team Payments.

```yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: spring-boot-service
  title: Spring Boot Service
  description: Create a Spring Boot service following platform standards.
spec:
  owner: group:default/platform-engineering
  type: service
```

In the form, the user picks the Component's owner:

```yaml
parameters:
  - title: Service information
    required:
      - componentOwner
    properties:
      componentOwner:
        title: Service owning group
        type: string
        description: Select the group responsible for operating the new service.
        ui:field: OwnerPicker
        ui:options:
          catalogFilter:
            kind: Group
```

The `componentOwner` value must be passed into the new Component's `catalog-info.yaml`. Do not change the Template's `spec.owner` based on this selection; doing so would alter template ownership per run and distort template maintenance accountability.

### 2.3. How to Choose an Appropriate Owner

- Pick a Group capable of maintaining the skeleton, actions, dependencies, and security policies of the template.
- Ensure the Group exists in the Catalog and has a stable entity reference.
- Choose a team authorized to review changes in the template repository.
- Specify a support contact channel or documentation link in `metadata.links` if your organization follows that convention.
- When transferring ownership, update `spec.owner` in the template and review the change as a governance update.

`spec.owner` is ownership metadata for displaying accountability in the Catalog. By itself, this field does not grant permission to run templates, assign repository permissions, or replace the Permission Framework.

## 3. Declaring the Template Type

### 3.1. spec.type Describes the Kind of Component Created

`spec.type` is a required Template field. It describes the type of Component the template generates, such as `service`, `website`, `library`, or `job`.

```yaml
spec:
  type: service
```

Backstage uses `type` to filter and group templates in the UI. This value should match `spec.type` in the generated Component descriptor. That way, when a user chooses a `service` template, the created Component is also classified as a `service` in the Catalog.

Example template creating a website:

```yaml
spec:
  type: website
```

And the generated Component:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: customer-portal
spec:
  type: website
  lifecycle: production
  owner: group:default/team-web
```

### 3.2. Type Is Not Kind, Tag, or Action Name

| Field | Function | Example |
| --- | --- | --- |
| `kind: Template` | Identifies this entity as a template. | `Template` |
| `spec.type` | Categorizes the kind of Component created. | `service`, `website`, `library` |
| `metadata.tags` | Keywords for searching and grouping templates. | `java`, `spring-boot`, `kubernetes` |
| `steps[].action` | Backend action executed. | `fetch:template`, `publish:github` |

Do not set `kind: service` on a Template. Do not put technologies like `spring-boot` in `spec.type` if the organization intends `type` to represent the Component category; technologies fit better in `metadata.tags`.

### 3.3. Building a Consistent Type Taxonomy

The Software Catalog accepts `type` as a string. Organizations need to agree on a taxonomy so users can filter and compare templates consistently.

Simple example taxonomy for DEVOPS_BACKSTAGE:

| Type | Purpose | Example Templates |
| --- | --- | --- |
| `service` | Backend service or API service. | Spring Boot Service, Node.js Service |
| `website` | Website or frontend application. | React Website, Documentation Portal |
| `library` | Reusable library shared across applications. | Java Library, TypeScript Package |
| `job` | Worker, scheduled job, or batch process. | Kubernetes CronJob |

This is a suggested organizational taxonomy, not a hardcoded Backstage enum. Maintain a reasonable number of types and use `tags` to describe frameworks, runtimes, clouds, or deployment targets.

## 4. Writing Title, Description, and Tags

### 4.1. metadata.title — Display Name

`metadata.title` is the friendly name shown in the UI. The title should tell users what kind of resource they are going to create.

```yaml
metadata:
  name: spring-boot-service
  title: Spring Boot Service
```

`metadata.name` is the stable technical identifier of the entity; `metadata.title` is a capitalized, spaced, readable label. Avoid generic titles like `Default Template` if the portal hosts multiple templates.

### 4.2. metadata.description — Concise Summary of Value and Scope

Description helps users decide whether a template suits their needs. A useful description should answer:

1. What artifact does the template produce?
2. Which use cases does it apply to?
3. What platform standards are pre-integrated?

Example:

```yaml
metadata:
  description: >
    Create a Spring Boot backend service with a standard Gradle structure,
    health endpoint, Dockerfile, CI pipeline, and catalog-info.yaml.
```

Avoid overly brief descriptions such as `Create service`, since it reveals nothing about language, runtime, or scaffolded contents. Do not dump full operational docs into metadata description either; use a brief summary so users pick the right template and place detailed guidance inside form steps or linked documentation.

### 4.3. metadata.tags — Enabling Search and Filtering

Tags are a list of strings attached to the template. The frontend can display them and use them to search/group templates.

```yaml
metadata:
  tags:
    - java
    - spring-boot
    - gradle
    - kubernetes
```

Choose tags based on technology, environment, or use case. Avoid repeating the title in unnecessary variations. The organization should standardize casing and spelling, e.g., `spring-boot` rather than mixing `SpringBoot` and `springboot`.

### 4.4. Additional Informational Annotations

Templates can carry annotations for integrations or UI display. For example, `backstage.io/time-saved` uses an ISO 8601 duration to estimate time saved by running the template:

```yaml
metadata:
  annotations:
    backstage.io/time-saved: PT4H
```

`PT4H` represents roughly four hours. This estimate should be grounded in reality; do not inflate it arbitrarily to make a template look appealing. Annotations do not replace `description`, `owner`, or `type`.

## 5. Writing Usage Guidelines Inside Forms

### 5.1. Guidance at the Input Step Level

`spec.parameters` is a JSON Schema describing fields users enter in the Scaffolder wizard. Each element in the list can be a separate step with:

- `title`: step heading.
- `description`: general instructions for the step.
- `required`: list of mandatory fields.
- `properties`: input fields and detailed descriptions.

Example:

```yaml
parameters:
  - title: Service information
    description: >
      Declare the name, purpose, and responsible team for the service.
      Use a short, lowercase name with hyphens.
    required:
      - name
      - componentOwner
    properties:
      name:
        title: Service name
        type: string
        description: >
          Unique service name, e.g., payment-api.
      componentOwner:
        title: Owning group
        type: string
        description: Select the Group responsible for operating the service.
        ui:field: OwnerPicker
        ui:options:
          catalogFilter:
            kind: Group
```

In the wizard, step-level `title` and `description` clarify the goal of the step. Property-level `description` explains exact input expectations, formatting, and valid examples.

### 5.2. Guidance at the Field Level

Each property can declare:

- `title`: displayed field label.
- `type`: data type such as `string`, `boolean`, `number`, `array`, or `object`.
- `description`: how to enter the value and what it means.
- `default`: suggested value when appropriate.
- `enum`, `pattern`, `minLength`, `maxLength`: data constraints.
- `ui:field` and `ui:options`: custom fields and UI options.

Example repository URL field:

```yaml
repoUrl:
  title: GitHub repository
  type: string
  description: >
    Select the organization/project and name for the new repository.
    The repository will be created on GitHub.
  ui:field: RepoUrlPicker
  ui:options:
    allowedHosts:
      - github.com
```

`RepoUrlPicker` provides an interface to select host, organization/project, and repository. `allowedHosts` restricts selectable hosts. If the template targets GitLab or Bitbucket repositories, configure hosts matching the backend's supported SCM integrations.

### 5.3. Using Multiple Steps to Reduce Cognitive Load

When a template requires extensive data, avoid dumping everything into one long form. Break it into steps matching the user's decision flow:

1. Basic information: name, description, owner.
2. Repository: SCM host, organization, repository name.
3. Runtime/deployment: Java version, region, namespace, or environment.

Example:

```yaml
parameters:
  - title: Service information
    description: Name the service and choose its owning group.
    required: [name, componentOwner]
    properties:
      name:
        type: string
        title: Service name
        description: Example: orders-api.
      componentOwner:
        type: string
        title: Service owner
        ui:field: OwnerPicker
        ui:options:
          catalogFilter:
            kind: Group

  - title: Repository
    description: Choose where to store source code and the repository name.
    required: [repoUrl]
    properties:
      repoUrl:
        type: string
        title: Repository URL
        ui:field: RepoUrlPicker
        ui:options:
          allowedHosts: [github.com]

  - title: Runtime
    description: Select a platform-supported Java version.
    required: [javaVersion]
    properties:
      javaVersion:
        type: string
        title: Java version
        enum: ['17', '21']
        default: '21'
```

Steps appear sequentially in the UI. For conditional forms, `when` can show a step depending on earlier answers; use this only when genuinely distinct configuration branches exist.

### 5.4. Writing Actionable Guidelines

A good description states clearly what the user needs to do and where the value will be used.

| Weak Description | Clearer Description |
| --- | --- |
| Enter name | Enter a unique service name using lowercase letters and hyphens, e.g., `orders-api`. |
| Choose owner | Select the Group responsible for handling alerts and operating the service. |
| Repository | Select the GitHub organization and new repository name to be created. |
| Java version | Select a Java version supported by the platform team; defaults to Java 21. |

Guidelines should align with validation. If a field has `pattern`, `enum`, or `minLength`, the description should explain that constraint so users do not have to guess why the form rejects an input.

## 6. Complete Example: Spring Boot Service Creation Template

The following example combines `owner`, `type`, metadata `description`, `tags`, and input guidance. The template fetches a skeleton from the `skeleton` folder, publishes a repository to GitHub, and registers the Component in the Catalog.

### 6.1. template.yaml File

```yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: spring-boot-service
  title: Spring Boot Service
  description: >
    Create a Spring Boot backend service with standard Gradle layout,
    Dockerfile, CI pipeline, and Software Catalog metadata.
  tags:
    - java
    - spring-boot
    - gradle
    - service
  annotations:
    backstage.io/time-saved: PT4H

spec:
  owner: group:default/platform-engineering
  type: service

  parameters:
    - title: Service information
      description: >
        Name the service and pick the team responsible for operations.
        The name must be unique within the organization.
      required:
        - name
        - componentDescription
        - componentOwner
      properties:
        name:
          title: Service name
          type: string
          description: >
            Use lowercase letters and hyphens, e.g., orders-api.
          minLength: 3
          maxLength: 40
          pattern: '^[a-z][a-z0-9-]+$'
        componentDescription:
          title: Service description
          type: string
          description: Briefly describe the business capability of the service.
          minLength: 10
        componentOwner:
          title: Service owning group
          type: string
          description: >
            Choose the Group accountable for operations, alerting, and service maintenance.
          ui:field: OwnerPicker
          ui:options:
            catalogFilter:
              kind: Group

    - title: Repository
      description: >
        Choose the GitHub organization and repository name to create.
        Verify that you have permission to create repositories in that organization.
      required:
        - repoUrl
      properties:
        repoUrl:
          title: GitHub repository
          type: string
          description: Select organization/project and repository name.
          ui:field: RepoUrlPicker
          ui:options:
            allowedHosts:
              - github.com

    - title: Runtime
      description: Choose a platform-supported runtime for the new service.
      required:
        - javaVersion
      properties:
        javaVersion:
          title: Java version
          type: string
          enum:
            - '17'
            - '21'
          default: '21'
          description: Java 21 is recommended for new services.

  steps:
    - id: fetchBase
      name: Generate source code from skeleton
      action: fetch:template
      input:
        url: ./skeleton
        values:
          name: ${{ parameters.name }}
          description: ${{ parameters.componentDescription }}
          owner: ${{ parameters.componentOwner }}
          javaVersion: ${{ parameters.javaVersion }}

    - id: publish
      name: Create GitHub repository
      action: publish:github
      input:
        repoUrl: ${{ parameters.repoUrl }}
        description: ${{ parameters.componentDescription }}
        defaultBranch: main

    - id: register
      name: Register Component in Catalog
      action: catalog:register
      input:
        repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
        catalogInfoPath: /catalog-info.yaml

  output:
    links:
      - title: Open repository
        url: ${{ steps.publish.output.remoteUrl }}
      - title: Open Component in Catalog
        icon: catalog
        entityRef: ${{ steps.register.output.entityRef }}
```

In this example, `spec.owner` is `platform-engineering`, the team maintaining the template. `componentOwner` is the parameter chosen by the user and passed into the skeleton to become the Component's owner. `spec.type: service` indicates the template produces a backend service.

`metadata.description` summarizes the overall result so users choose the template. Step-level and property-level descriptions guide users on entering specific inputs.

### 6.2. skeleton/catalog-info.yaml File

The `skeleton` directory holds the files to be copied and rendered. Example Component descriptor:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: ${{ values.name }}
  description: ${{ values.description }}
  tags:
    - java
    - spring-boot
spec:
  type: service
  lifecycle: experimental
  owner: ${{ values.owner }}
```

Points to verify:

- The Component's `spec.type` is `service`, matching the Template's `spec.type`.
- The Component's `spec.owner` receives the value from parameter `componentOwner`.
- `metadata.name` and `metadata.description` receive user-entered values.
- The `fetch:template` action passes parameters into `values`, so the skeleton uses `values.*`.

In `template.yaml`, expressions reading form inputs use `parameters.*`; in rendered skeleton files, data passed to `fetch:template` is accessed via `values.*`.

### 6.3. Directory Structure

```text
spring-boot-service/
├── template.yaml
└── skeleton/
    ├── catalog-info.yaml
    ├── build.gradle
    ├── Dockerfile
    ├── README.md
    └── src/
        └── main/
            └── java/
```

Placing `template.yaml` alongside the `skeleton` directory allows `fetch:template` to reference `./skeleton` relative to the template's location. When restructuring directories, verify the URL and copied files.

## 7. Adding the Template to the Software Catalog

After authoring the template, add it to the Catalog so it appears on the Create page. You can register a Location pointing to `template.yaml` or use an appropriate discovery/provider for the template repository.

Example static Location configuration:

```yaml
catalog:
  locations:
    - type: url
      target: https://github.com/acme/platform-templates/blob/main/spring-boot-service/template.yaml
```

The backend needs appropriate Scaffolder/Catalog modules, and actions invoked by the template must be registered. A template calling `publish:github` or `catalog:register` will fail if the backend lacks those actions or SCM credentials are unconfigured.

Once the Catalog ingests it successfully:

1. Open `/create`.
2. Search for `Spring Boot Service`.
3. Verify `title`, `description`, `tags`, `owner`, and `type`.
4. Select the template to launch the wizard.
5. Read each step's description and enter inputs.
6. Check the Review page before creating.
7. Monitor task status and open output links when finished.

## 8. Testing Metadata and Guidance Quality

### 8.1. Checking Displayed Information

Try answering these questions using only the information on the template card:

- What kind of software does the template create?
- Which language/framework does it use?
- Which team maintains the template?
- Is the template meant for a website, service, or library?
- Is a different template needed for another use case?

If users must open the repository or ask the platform team to answer these basic questions, metadata is insufficient.

### 8.2. Checking Wizard Guidance

- Does every step have a `title` showing its purpose?
- Does every step have a `description` explaining what information the user is about to provide?
- Does every field have a clear `title` and `description`?
- Are mandatory fields listed in `required`?
- Are defaults set only when genuinely safe and appropriate?
- Do validated fields state the valid format in their description?
- Does the owner picker filter to only the desired entity types?
- Does the repository picker allow only supported SCM hosts?
- Does the form avoid asking users to enter secrets in ordinary fields?

### 8.3. Using the Template Editor and Dry-Run

Backstage provides a Template Editor at the default route `/create/edit`. This tool allows loading a local template directory, editing forms, previewing fields, and running tests in dry-run mode.

Dry-run helps inspect rendered file outputs and action logs. Use it to catch:

- Parameters not passed into `fetch:template`.
- Variable name mismatches between `parameters`, `values`, and skeleton.
- Missing required fields or invalid schemas.
- Generated files with wrong owner/type.
- Actions receiving malformed inputs.

Dry-run does not replace real integration testing with SCMs, credentials, and the Catalog. After dry-run checks pass, test against a sandbox organization/repository before publishing the template organization-wide.

## 9. Common Errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Template does not appear in `/create` | Template not yet ingested by Catalog or YAML fails schema | Check Location/provider, backend logs, and Template API version |
| Owner displays incorrectly | `spec.owner` points to nonexistent Group/User or entity ref has wrong namespace | Verify owner entity in Catalog and use full entity reference |
| Users think Platform Engineering owns new services | Confusing Template `spec.owner` with Component owner parameter | Rename field to `componentOwner`, clarify description, and pass to Component descriptor |
| Template sorted into wrong category | `spec.type` inconsistent with Component type or org taxonomy | Standardize `type` and match generated Component value |
| Template card fails to explain output | `metadata.description` too generic | Describe product type, framework, and included standards |
| Users confused about what to enter | Missing `description` on parameter step or property | Write specific guidelines, examples, and valid constraints |
| `OwnerPicker` displays too many entities | `catalogFilter` not limiting kind or namespace properly | Configure Group/User filter per ownership policy |
| Repository picker does not work | Host missing from `allowedHosts` or SCM integration unconfigured | Verify host, integration, and credentials |
| Generated files keep raw placeholders | Using `parameters.*` in skeleton instead of `values.*`, or not passing values to fetch action | Compare parameter names, `values` map, and skeleton expressions |
| Component has different owner/type than selected | Skeleton uses wrong parameter or hardcodes `spec.type` | Inspect rendered `catalog-info.yaml` before register step |
| Publish action fails | Backend lacks action, lacks credentials, or caller lacks repo creation rights | Check action registration, SCM integration, and account permissions |
| Register action fails | Repository not published yet or wrong `repoContentsUrl`/catalog path | Check publish step output and `catalog-info.yaml` location |

## 10. Practical Exercise: Standardizing DEVOPS_BACKSTAGE Templates

### Scenario

The Platform Engineering team maintains three templates: Spring Boot Service, React Website, and Java Library. Currently the templates have generic titles, omit clear owners, and lack form guidance.

Standardize metadata and usage guidance for all three templates according to these principles:

1. `spec.owner` points to the Group maintaining the template.
2. `spec.type` accurately reflects the Component type created.
3. `metadata.description` states the scaffolded output and usage scope.
4. `metadata.tags` includes technologies and search keywords.
5. Steps and fields in `spec.parameters` have clear instructions for first-time users.
6. The new Component's owner is chosen separately by the template runner.

### Step 1. Define Metadata per Template

| Template | `spec.owner` | `spec.type` | Suggested Tags |
| --- | --- | --- | --- |
| Spring Boot Service | `group:default/platform-engineering` | `service` | `java`, `spring-boot`, `gradle` |
| React Website | `group:default/platform-engineering` | `website` | `react`, `typescript`, `frontend` |
| Java Library | `group:default/platform-engineering` | `library` | `java`, `gradle`, `library` |

### Step 2. Write Descriptions

Examples for the three templates:

- **Spring Boot Service:** Create a Spring Boot backend service with standard Gradle layout, health endpoint, Dockerfile, and CI pipeline.
- **React Website:** Create a React/TypeScript frontend configured with linting, tests, build, and static hosting deployment.
- **Java Library:** Create a Java library with Gradle, unit tests, versioning rules, and a package publishing pipeline.

### Step 3. Write Parameter Guidance

For each template, include at minimum:

- A basic info step explaining naming rules and how to pick the Component owner.
- A repository step explaining the SCM host and repo creation permissions.
- A runtime/framework configuration step explaining options and default values.

### Step 4. Synchronize Owner and Type into the Component

Check each template's skeleton to ensure:

- The Component's `spec.type` matches the Template's `spec.type`.
- The Component's `spec.owner` receives the user-selected value.
- `metadata.name` and `metadata.description` render properly.
- The Template's owner is not assigned as default to every Component without an explicit ownership decision.

### Step 5. Test in the Template Editor

Load each template into `/create/edit`, test the form, run dry-run, and inspect output files. Then publish to a sandbox repository and verify the Component appears in the Catalog with the right owner/type.

### Completion Criteria

- [ ] Template has a stable `metadata.name` and clear `metadata.title`.
- [ ] `spec.owner` points to the right Group/User maintaining the template.
- [ ] `spec.type` aligns with the type of Component generated.
- [ ] `description` clearly describes outputs and use cases.
- [ ] `tags` help users search by technology/purpose.
- [ ] Parameter steps and fields provide concrete instructions.
- [ ] Template owner and Component owner are kept distinct.
- [ ] Dry-run generates proper files and expressions render completely.

### Self-Check Questions

**1. Who does the Template's `spec.owner` represent?**

It is the Group/User ultimately responsible for developing, maintaining, and supporting the template.

**2. Is the Template's `spec.owner` the owner of the generated Component?**

No. The Component's owner should be a user-chosen parameter written into the Component's `catalog-info.yaml`.

**3. What is the Template's `spec.type` used for?**

It categorizes the type of Component the template produces, supports template filtering, and should match the Component's `spec.type`.

**4. Does `metadata.description` replace guidance inside the form?**

No. The metadata description summarizes the template so users can pick it. Input instructions should go in the `description` of each parameter step and property.

**5. Why does the skeleton use `values.name` instead of `parameters.name`?**

Form values are passed to `fetch:template` via the `values` property. Skeleton files are rendered inside that context, whereas `parameters` is used inside `template.yaml` itself.

**6. Does `spec.owner` automatically grant permission to edit or run the template?**

No. It describes ownership in the Catalog. Access and task execution permissions must be managed using proper authentication, authorization, and permission policies.

## References

- [Backstage — Writing Templates](https://backstage.io/docs/features/software-templates/writing-templates/): metadata, parameters, steps, form descriptions, owner picker, template editor, and presentation.
- [Backstage — Adding your own Templates](https://backstage.io/docs/features/software-templates/adding-templates/): storing templates, registering in the Catalog, and using the Create UI.
- [Backstage — Descriptor Format: Kind Template](https://backstage.io/docs/features/software-catalog/descriptor-format/): `spec.owner`, `spec.type`, `tags`, and meaning of template owner.
- [Backstage — Software Templates](https://backstage.io/docs/features/software-templates/): selecting templates, filling forms, reviewing, running tasks, and viewing results.

## Conclusion

A user-friendly Software Template requires clear metadata and well-guided forms. `spec.owner` identifies the team maintaining the template; `spec.type` categorizes the Component the template creates; `metadata.title`, `description`, and `tags` help developers pick the right tool. Descriptions in `spec.parameters` guide users to supply accurate inputs. For DEVOPS_BACKSTAGE, separating the template owner from the new Component's owner and keeping `type` consistent between Template and Component keeps the self-service workflow understandable, accountable, and consistent in the Software Catalog.
