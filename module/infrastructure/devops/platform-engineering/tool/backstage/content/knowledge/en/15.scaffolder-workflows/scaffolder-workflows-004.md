# Registering the Catalog Descriptor of a New Component

> **Module:** DEVOPS_BACKSTAGE  
> **Chapter:** Scaffolder Workflows  
> **Objective:** Complete the component creation lifecycle using Backstage Software Templates: generate the descriptor in the repository, publish source code to SCM, register the descriptor with the Software Catalog, and verify that the entity has been ingested. This lesson focuses on the `catalog:register` action, its inputs/outputs, nested paths in monorepos, access permissions, and error handling.

## 1. Role of the Registration Step in a Scaffolder Workflow

A Software Template typically performs several consecutive steps: collecting information, generating content from a skeleton, publishing a repository, and registering the component in the Software Catalog. The registration step connects the newly created repository with the Catalog so the component can be searched and its owner, System relationships, APIs, and operational links can be viewed.

A typical workflow:

1. The user selects a template and enters the name, owner, system, and target repository.
2. Scaffolder creates a workspace for the run.
3. The `fetch:template` action builds files from the skeleton and replaces placeholders.
4. The `publish:github` action (or equivalent provider action) creates the repository and pushes the contents to SCM.
5. The `catalog:register` action registers the descriptor file's URL with the Catalog.
6. The Catalog ingests, reads, and processes the descriptor to create the entity.
7. Scaffolder returns the repository link and Catalog entity link to the user.

The register step typically comes after publish because the Catalog needs an accessible URL pointing to the descriptor already stored in SCM. If registration runs before the file exists or before the repository is published, the Catalog cannot read the source.

~~~mermaid
flowchart TD
  User["User fills out template"]
  Form["Validate parameters"]
  Fetch["fetch:template<br/>Create workspace"]
  Publish["publish:github / gitlab / bitbucket"]
  Register["catalog:register"]
  Location["Catalog Location"]
  Process["Catalog ingestion<br/>processing + stitching"]
  Entity["Component / API / Resource"]
  Output["Output: repository + entityRef"]

  User --> Form --> Fetch --> Publish --> Register
  Register --> Location --> Process --> Entity --> Output
  Publish --> Output
~~~

## 2. Distinguishing Catalog Descriptor, Location, and Catalog Entity

Three objects commonly appear in the workflow but serve different roles:

| Object | Meaning | Where It Exists |
| --- | --- | --- |
| Catalog descriptor | YAML file describing a Component, API, Resource, System, or Location | Repository or source URL |
| Location registration | Record telling the Catalog which URL to ingest | Software Catalog |
| Catalog entity | Entity that has been read, validated, processed, and stored in the Catalog | Catalog database/API |

For example, `catalog-info.yaml` describes the Component `payments-api`. The `catalog:register` action registers the URL to this file. The Catalog reads the file and creates the entity `component:default/payments-api`.

Registering a descriptor does not mean the action writes a Component directly to the database. It creates a Location so the Catalog ingests data from the source of truth. The YAML file remains managed in Git; later metadata changes need to be committed to the repository and refreshed/re-ingested by the Catalog.

~~~mermaid
flowchart LR
  Git["Git repository<br/>catalog-info.yaml"] --> URL["Location URL"]
  URL --> Registration["Location registration"]
  Registration --> Ingest["Catalog ingestion"]
  Ingest --> Entity["Catalog entity"]
  Entity --> UI["Catalog UI / API"]
~~~

This keeps descriptor change history in Git, supports code review, and enables the Catalog to reconstruct data from the authoritative source.

## 3. Preparing the Descriptor Before Registration

A minimal Component descriptor typically declares `apiVersion`, `kind`, `metadata.name`, and `spec.type`. For components operated within an organization, `owner`, `lifecycle`, and `System` should also be declared if corresponding entities exist.

Example `catalog-info.yaml`:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  title: Payments API
  description: API for processing payment transactions
  tags:
    - java
    - spring-boot
    - payments
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  system: system:default/commerce
~~~

Field meanings:

- `apiVersion` specifies the descriptor schema version.
- `kind` specifies the entity kind; for example, `Component`.
- `metadata.name` is the stable identifier of the entity within its namespace.
- `metadata.title` and `description` help the Catalog display readable information.
- `spec.type` classifies the component, such as `service`, `website`, or `library`.
- `spec.lifecycle` represents the lifecycle stage per organizational conventions.
- `spec.owner` points to the responsible User or Group.
- `spec.system` associates the component with a System.
- `annotations` provide metadata for plugins, such as TechDocs.

The full entity reference for the example is `component:default/payments-api`. Referenced Groups and Systems must exist or be synced into the Catalog from an appropriate source. Do not use arbitrary owner names just because a form allows text input.

### 3.1. The Descriptor Must Be Properly Generated by the Template

In the skeleton, the descriptor can contain placeholders:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: ${{ values.name }}
  description: ${{ values.description }}
spec:
  type: service
  lifecycle: experimental
  owner: ${{ values.owner }}
  system: ${{ values.system }}
~~~

The `fetch:template` action receives values from `parameters` and renders the file:

~~~yaml
steps:
  - id: fetch
    name: Create source and descriptor
    action: fetch:template
    input:
      url: ./skeleton
      values:
        name: ${{ parameters.name }}
        description: ${{ parameters.description }}
        owner: ${{ parameters.owner }}
        system: ${{ parameters.system }}
~~~

Verify the file path in the workspace before publishing. If the skeleton is missing `catalog-info.yaml`, has the wrong file name, or renders placeholders as empty strings, the `register` action will not be able to create the expected entity.

## 4. What Inputs Does catalog:register Accept?

The built-in `catalog:register` action supports two main input forms. Choose one of the two forms for each step.

| Input | When Used | Meaning |
| --- | --- | --- |
| catalogInfoUrl | Absolute URL of the descriptor file is already known | Registers the URL pointing directly to the catalog descriptor |
| repoContentsUrl + catalogInfoPath | Root URL of the repository directory tree is available | Uses SCM integration to resolve the descriptor path from the repository root |
| optional | Location might already be registered and the workflow accepts that case | Makes registration optional; defaults to `false` |

### 4.1. Using repoContentsUrl and catalogInfoPath

This is the standard approach after a publish action. `repoContentsUrl` must be an absolute URL pointing to the root directory tree of the repository. `catalogInfoPath` is the relative path from the repository root to the descriptor file; if omitted, the action uses `/catalog-info.yaml`.

~~~yaml
- id: register
  name: Register component in Catalog
  action: catalog:register
  input:
    repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
    catalogInfoPath: /catalog-info.yaml
~~~

The action uses the SCM integration matching the host of `repoContentsUrl` to resolve the descriptor's URL. Therefore, that host must be configured in Backstage's `integrations`.

Do not substitute `remoteUrl` or the repository webpage URL for `repoContentsUrl` if the publish action output already provides `repoContentsUrl`. The two URLs serve different purposes: `remoteUrl` is typically used to create a link for users, whereas `repoContentsUrl` is an input for reading repository contents.

### 4.2. Using catalogInfoUrl

If the descriptor already exists and has an absolute URL, it can be passed directly:

~~~yaml
- id: register-existing
  name: Register existing descriptor
  action: catalog:register
  input:
    catalogInfoUrl: ${{ parameters.catalogInfoUrl }}
~~~

The URL must point to a descriptor file that Backstage can read via an integration/URL Reader. This approach fits templates that onboard an existing repository or when the descriptor URL comes from an earlier step.

Do not pass both `catalogInfoUrl` and `repoContentsUrl` in the same input. The action schema selects one of the two forms.

### 4.3. What Does optional Mean?

By default, `optional` is `false`. When the location already exists, the add location operation may return a conflict error and fail the step. Set `optional: true` when the workflow accepts that the location may already have been registered beforehand.

~~~yaml
- id: register
  name: Ensure descriptor is registered
  action: catalog:register
  input:
    repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
    catalogInfoPath: /catalog-info.yaml
    optional: true
~~~

In the current implementation, `optional` ignores errors during registration as well as errors during the subsequent dry-run pass. Therefore, it should not be used to mask all Catalog errors. When enabling `optional`, the workflow should inspect outputs, verify the entity in the Catalog, and have separate monitoring if the URL or descriptor is invalid.

## 5. Action Outputs and How to Use Them in Workflows

`catalog:register` provides key outputs:

| Output | Meaning | How to Use |
| --- | --- | --- |
| catalogInfoUrl | Resolved descriptor URL | Reference logs or display the source link if needed |
| entityRef | Entity reference discovered during descriptor analysis | Create a link to open the entity in the Catalog |

Example template output:

~~~yaml
output:
  links:
    - title: Repository
      url: ${{ steps.publish.output.remoteUrl }}
    - title: Open in Catalog
      icon: catalog
      entityRef: ${{ steps.register.output.entityRef }}
~~~

Do not confuse `entityRef` with `catalogInfoUrl`. `entityRef` is an entity identifier such as `component:default/payments-api`; `catalogInfoUrl` is the URL of the source YAML file.

In the current implementation, the action runs a location registration pass followed by a dry-run to extract entities from the descriptor. When entities are found, the action prioritizes a `Component` whose name does not start with `generated-`, then selects another matching entity. If no entity can be parsed, the `entityRef` output may not be produced. Check the action source/version if the workflow relies on specific entity selection behavior.

## 6. Combining Publish and Register in One Template

Complete GitHub workflow example:

~~~yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: create-service
  title: Create a new service
  description: Create a repository and register the component in the Catalog
spec:
  owner: group:default/platform
  type: service
  parameters:
    - title: Component Information
      required:
        - name
        - owner
      properties:
        name:
          title: Component name
          type: string
          pattern: '^[a-z0-9]+(-[a-z0-9]+)*$'
        owner:
          title: Owner
          type: string
          ui:field: OwnerPicker
          ui:options:
            catalogFilter:
              - kind: Group
            allowArbitraryValues: false
    - title: Repository
      required:
        - repoUrl
      properties:
        repoUrl:
          title: Repository Location
          type: string
          ui:field: RepoUrlPicker
          ui:options:
            allowedHosts:
              - github.com

  steps:
    - id: fetch
      name: Create source
      action: fetch:template
      input:
        url: ./skeleton
        values:
          name: ${{ parameters.name }}
          owner: ${{ parameters.owner }}

    - id: publish
      name: Publish repository
      action: publish:github
      input:
        repoUrl: ${{ parameters.repoUrl }}
        description: Service ${{ parameters.name }}
        defaultBranch: main

    - id: register
      name: Register component
      action: catalog:register
      input:
        repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
        catalogInfoPath: /catalog-info.yaml

  output:
    links:
      - title: Repository
        url: ${{ steps.publish.output.remoteUrl }}
      - title: Open in Catalog
        icon: catalog
        entityRef: ${{ steps.register.output.entityRef }}
~~~

Importance of order:

- `fetch` creates files in the workspace.
- `publish` creates the repository and provides the `repoContentsUrl` output.
- `register` uses that output to locate the descriptor and register the Location.
- `output` displays the repository and entity reference.

If `publish` fails, `register` should not run because there is no valid repository URL. If `register` fails, the repository may already have been created successfully while the entity has not appeared in the Catalog; clearly notify users so they can resolve or retry registration without creating another repository.

## 7. Registering a Descriptor in a Monorepo

In a monorepo, the descriptor may reside in a subdirectory rather than at the root. For example:

~~~text
commerce-platform/
├── catalog-info.yaml
├── services/
│   ├── payments/
│   │   └── catalog-info.yaml
│   └── identity/
│       └── catalog-info.yaml
└── libraries/
    └── pricing/
        └── catalog-info.yaml
~~~

If the publish action returns `repoContentsUrl` pointing to the repository root, set `catalogInfoPath` to the descriptor's location:

~~~yaml
- id: register-payments
  name: Register Payments API
  action: catalog:register
  input:
    repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
    catalogInfoPath: /services/payments/catalog-info.yaml
~~~

If a workflow creates multiple components in a monorepo, you can register each descriptor with multiple steps or create a root Location descriptor pointing to child files via `spec.targets`.

Example Location descriptor:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Location
metadata:
  name: commerce-platform-components
spec:
  type: url
  targets:
    - ./services/payments/catalog-info.yaml
    - ./services/identity/catalog-info.yaml
    - ./libraries/pricing/catalog-info.yaml
~~~

When registering the root Location file, the Catalog ingests the Location and its declared targets. This helps manage multiple entities from a single entry point, but relative paths must match the Location file's placement and all targets must be readable.

Do not register the monorepo root descriptor if that file does not exist. An incorrect path can cause the Catalog to record a processing error or fail the action immediately during parsing.

## 8. Registering an Existing Repository

Not every workflow creates a new repository. An onboarding template may simply accept a descriptor URL from the user and register it in the Catalog.

~~~yaml
parameters:
  - title: Existing Repository
    required:
      - catalogInfoUrl
    properties:
      catalogInfoUrl:
        title: catalog-info.yaml URL
        type: string
        description: Absolute URL to the existing descriptor in SCM

steps:
  - id: register-existing
    name: Register existing component
    action: catalog:register
    input:
      catalogInfoUrl: ${{ parameters.catalogInfoUrl }}

output:
  links:
    - title: Open in Catalog
      entityRef: ${{ steps.register-existing.output.entityRef }}
~~~

With this workflow:

- Fetching a skeleton is unnecessary if only registering a descriptor.
- Publishing a repository is unnecessary.
- The URL must point to a valid descriptor readable by the backend.
- Hosts/URLs should be restricted by onboarding policy to prevent registering unwanted sources.
- If the entity is already registered, handle conflict cases or use `optional` with result verification.

This is a suitable workflow for onboarding legacy services, repositories managed by other teams, or components already existing in SCM.

## 9. How Does the Catalog Process a Descriptor After Registration?

Once the action successfully registers the Location, the Catalog receives the URL and feeds the source into its processing pipeline. This process includes:

1. **Ingestion:** The Catalog receives the Location and fetches the descriptor contents.
2. **Parsing:** Reads the YAML and identifies entity `kind`/`apiVersion`.
3. **Validation:** Checks schema, metadata, and required fields.
4. **Processing:** Processors normalize data, build relations, or handle annotations.
5. **Stitching:** Combines the processed entity with its relations and error states.
6. **Persistence/API:** Stores the entity and serves it through the Catalog API.

~~~mermaid
flowchart TD
  Location["Registered Location"]
  Read["Read descriptor URL"]
  Parse["Parse YAML"]
  Validate["Validate schema"]
  Process["Processors"]
  Stitch["Stitch entity + relations"]
  Persist[("Catalog database")]
  API["Catalog API"]
  UI["Entity page"]

  Location --> Read --> Parse --> Validate --> Process --> Stitch --> Persist --> API --> UI
~~~

Successful Location registration and the entity being ready in the UI are two separate milestones. Processing can happen asynchronously. If the entity does not appear immediately, check the Catalog processing status, location, and logs before re-running the entire template.

### 9.1. Refreshing When the Descriptor Changes

After the repository is published, owners can update `catalog-info.yaml` with new commits. The Catalog refreshes on a schedule or via configured refresh/provider mechanisms. If immediate verification is needed, an entity/location refresh can be requested via the UI or Catalog API according to granted permissions.

There is no need to create a new repository just to update metadata. Keep the descriptor in the source of truth and let the Catalog resync.

## 10. Access Permissions and Credentials During Registration

The `catalog:register` action calls the Catalog service to add a Location. In the current implementation, the handler retrieves the initiator's credentials via `ctx.getInitiatorCredentials()` and passes them into `catalog.addLocation`. Therefore, the initiator's permissions and Catalog backend permission configuration can affect the outcome. Check the policy for Location creation on the Catalog backend; do not assume repository publish permission automatically includes permission to register a Location.

Layers to verify:

- The user is signed in and Scaffolder identifies the initiator.
- The Scaffolder backend can call the Catalog service.
- The Catalog backend permits Location registration under active permissions/policies.
- SCM integration can read the host and repository URL.
- Private repositories allow the selected credentials to access the descriptor.
- The URL is not blocked by policy or URL Reader configuration.

Do not assume the token used to publish the repository is automatically the credential used by the Catalog to read the descriptor. The publish action and Catalog URL Reader may use different credentials. For private repositories, check how the SCM integration/credential provider grants read access to the Catalog.

### 10.1. Restricting Allowed Registration Sources

If a template allows users to enter an arbitrary `catalogInfoUrl`, restrict hosts and validate URLs on the backend. Do not rely on frontend pickers/filters as the sole security boundary.

An internal workflow may allow only repositories belonging to approved organizations. Policies must be enforced on the backend before registering a Location to prevent ingesting data sources outside governance scope.

## 11. Handling Duplicate Registrations and Workflow Re-runs

Location registrations are identified by type and target. When the same URL is already registered, the Catalog may return a conflict. If a workflow is retried after publish succeeded but before register finished, identify the current repository and location before re-running.

Scenarios:

| Scenario | Typical Result | Resolution |
| --- | --- | --- |
| Descriptor URL never registered | Creates a new Location | Proceed to check the entity |
| URL already registered | Conflict when `optional` is `false` | Check existing location and consider `optional` |
| Entity exists but managed by another Location | Should not create a duplicate location | Identify the current source of truth |
| Publish succeeded, register failed | Repository exists but Catalog has not ingested it | Retry only the register step after fixing the error |
| Invalid YAML descriptor | Registration or dry-run may fail/processing error | Fix source file and refresh |
| URL readable but contains no entities | `entityRef` output may be missing | Check file, kind, and descriptor |
| Private URL missing credentials | Catalog cannot read the file | Configure proper SCM integration/credentials |

### 11.1. optional Is Not a General Idempotency Mechanism

`optional: true` is helpful when a location may already exist, but it must not be treated as proof that the entity was properly registered. If the action ignores errors, the `catalogInfoUrl` output may still be produced while `entityRef` is absent.

For critical workflows, include a verification step after `register`:

- Is `entityRef` output present?
- Does the entity reference match the expected `kind`/`namespace`/`name`?
- Does the entity appear in the Catalog API?
- Does the entity have any processing errors?
- Is the entity managed by the expected location?

If full workflow idempotency is needed, explicitly design checks for existing repositories, handle publish retries, and inspect locations before creating new ones. Do not rely solely on `optional`.

## 12. Testing and Troubleshooting

### 12.1. Checking Outputs and URLs

After running a workflow, record:

- `repoContentsUrl` from the publish step.
- `catalogInfoPath` that was passed.
- `catalogInfoUrl` output from register.
- `entityRef` output if available.
- Location target in the Catalog.

Do not log credentials. URLs and entity references may be logged provided they do not contain sensitive data.

### 12.2. Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| No integration found for host | Host in `repoContentsUrl` is not declared in `integrations` | Add the integration for the correct host |
| 404 when reading descriptor | Incorrect `catalogInfoPath` or file not published yet | Check branch, path, and publish output |
| 401 Unauthorized | SCM credentials missing or expired | Check URL Reader/integration credentials |
| 403 Forbidden | User/App lacks repo read permission or Location registration permission | Check repository permissions and Catalog policy |
| Conflict location already exists | URL has already been registered | Check existing location; consider `optional` |
| Missing `entityRef` output | Dry-run found no entities or `optional` ignored error | Check descriptor and Catalog result |
| Entity has processing error | Invalid YAML/schema, invalid target reference, or processor error | View processing status and fix source |
| Entity does not appear immediately | Catalog processing is asynchronous or refresh not finished | Check location and refresh status |
| Registered wrong entity | Descriptor defines multiple entities or output prioritized another entity | Use a dedicated descriptor file or inspect `entityRef` |
| Re-running template creates duplicate repo | Publish step is not idempotent | Check repo before publishing or design custom retry |

### 12.3. Distinguishing Action Errors from Catalog Processing Errors

- **Action failure:** The Scaffolder step reports an error, e.g., integration not found, URL fails to resolve, or Catalog `addLocation` is rejected.
- **Action succeeded but processing failed:** The Location was registered, but the Catalog cannot read/validate/process the descriptor.
- **Both action and processing succeeded:** The Location is registered and the entity appears in the Catalog.

Do not rely solely on the Scaffolder task status to conclude that the entity is ready. Inspect the entity in the Catalog as well.

## 13. Hands-On Exercise: Creating a Repository and Registering Payments API

### Objective

Create the `payments-api` repository from a template, publish the descriptor to GitHub, and register the component in the Software Catalog.

### Step 1 — Create the Skeleton

Create a `skeleton` directory with the following files:

~~~text
skeleton/
├── catalog-info.yaml
├── README.md
└── src/
    └── main/
~~~

Contents of `catalog-info.yaml`:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: ${{ values.name }}
  description: ${{ values.description }}
spec:
  type: service
  lifecycle: experimental
  owner: ${{ values.owner }}
  system: system:default/commerce
~~~

### Step 2 — Declare Template Parameters

- `name`: component name, lowercase and hyphen pattern.
- `description`: service description.
- `owner`: `OwnerPicker` restricted to `Group`.
- `repoUrl`: `RepoUrlPicker` restricted to `github.com` and the `lab` organization.

### Step 3 — Fetch and Publish

~~~yaml
steps:
  - id: fetch
    name: Fetch skeleton
    action: fetch:template
    input:
      url: ./skeleton
      values:
        name: ${{ parameters.name }}
        description: ${{ parameters.description }}
        owner: ${{ parameters.owner }}

  - id: publish
    name: Publish repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}
      description: ${{ parameters.description }}
      defaultBranch: main
~~~

### Step 4 — Register the Descriptor

~~~yaml
  - id: register
    name: Register component
    action: catalog:register
    input:
      repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
      catalogInfoPath: /catalog-info.yaml
~~~

### Step 5 — Output Result Links

~~~yaml
output:
  links:
    - title: Repository
      url: ${{ steps.publish.output.remoteUrl }}
    - title: Open in Catalog
      icon: catalog
      entityRef: ${{ steps.register.output.entityRef }}
~~~

### Step 6 — Verify

1. Open the repository and confirm `catalog-info.yaml` was committed.
2. Check the URLs returned by the publish action.
3. Open the Catalog and search for the component `payments-api`.
4. Verify `owner`, `System`, `lifecycle`, and `description`.
5. Check the location providing the entity.
6. If the entity has not appeared yet, inspect processing status and logs.
7. Re-run only the register step after resolving any cause, avoiding re-creating the repository.

### Test Matrix

| Case | Expected Result |
| --- | --- |
| Descriptor at root | Registration with `/catalog-info.yaml` succeeds |
| Descriptor in subdirectory | Registration with correct `catalogInfoPath` succeeds |
| Host missing integration config | Action reports integration error |
| Invalid descriptor URL | Action or Catalog processing reports error |
| Location already exists, `optional` false | Action reports conflict |
| Location already exists, `optional` true | Action continues per optional semantics; entity still needs verification |
| Owner Group does not exist | Catalog validation/processing reports error or relation is not created as expected |
| Publish succeeds and descriptor is valid | Entity appears in Catalog after processing |

## 14. Mistakes to Avoid

- **Using remoteUrl instead of repoContentsUrl:** the two outputs serve different purposes.
- **Registering before publishing:** the Catalog cannot read the source file.
- **Wrong catalogInfoPath:** especially with monorepos and descriptors in subdirectories.
- **Assuming register writes the Component directly to the database:** the action registers a Location for the Catalog to ingest the source.
- **Assuming a successful task means the entity is ready:** Catalog processing can be asynchronous.
- **Using optional to hide all errors:** `optional` can mask errors and omit `entityRef`.
- **Not checking entityRef:** the workflow may display an empty or wrong entity link.
- **Leaving the descriptor without an owner:** the component appears without clear ownership.
- **Confusing publish credentials with Catalog read credentials:** the two steps may use different credentials.
- **Retrying the entire template when only register failed:** may create a duplicate repository.
- **Registering arbitrary URLs without an allowlist:** expands Catalog data sources outside organizational governance.

## 15. Pre-Release Checklist for Scaffolder Workflows

- [ ] Skeleton contains the descriptor in the right location.
- [ ] Descriptor has valid `apiVersion`, `kind`, `metadata.name`, and `spec`.
- [ ] Owner/System references point to valid entities.
- [ ] `fetch:template` renders placeholders accurately.
- [ ] Publish action finishes before `catalog:register`.
- [ ] Uses the publish action's `repoContentsUrl` output.
- [ ] `catalogInfoPath` points to the exact file from the repository root.
- [ ] SCM integration is configured for the host.
- [ ] `catalog:register` uses exactly one of the two input forms.
- [ ] `optional` is enabled only when the workflow genuinely accepts pre-existing locations.
- [ ] Permissions and credentials for Catalog/SCM have been verified.
- [ ] `entityRef` output is checked before creating links.
- [ ] Catalog processing status is verified after registration.
- [ ] Retrying register does not re-publish the repository.
- [ ] Logs provide sufficient diagnostic detail without exposing tokens/secrets.
- [ ] Tested with root descriptor, monorepo path, private repository, and duplicate location.

## References

- [Backstage — Writing Templates](https://backstage.io/docs/features/software-templates/writing-templates/): template structure, parameters, steps, publish, and `catalog:register`.
- [Backstage — Adding Templates](https://backstage.io/docs/features/software-templates/adding-templates/): adding templates to the Catalog and refreshing locations.
- [Backstage — Catalog Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/): Component and Location descriptor structure.
- [Backstage — Registering a Component](https://backstage.io/docs/getting-started/registering-a-component/): registering descriptors and repositories in the Catalog.
- [Backstage — Software Catalog API](https://backstage.io/docs/features/software-catalog/api/): Locations API, adding locations, and conflicts when URLs already exist.
- [Backstage — catalog:register implementation](https://github.com/backstage/backstage/blob/master/plugins/scaffolder-backend/src/scaffolder/actions/builtin/catalog/register.ts): input schema, URL resolution, `optional`, initiator credentials, and `entityRef` output.

> **Version Note:** Inputs/outputs and implementation details of built-in actions may vary across `@backstage/plugin-scaffolder-backend` package versions. This lesson uses the two input forms `catalogInfoUrl` and `repoContentsUrl`/`catalogInfoPath` supported by the current implementation; verify the action in your pinned Backstage version before releasing workflows.
