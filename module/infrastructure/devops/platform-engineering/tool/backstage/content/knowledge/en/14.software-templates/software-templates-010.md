# Managing Template Versions and Compatibility Commitments for Users

## 1. Why Do Software Templates Need Versioning?

In the **DEVOPS_BACKSTAGE** module, Software Templates provide golden paths for developers to bootstrap services, websites, libraries, APIs, or infrastructure configs following organizational standards. A template can create a repository, generate source code, add CI/CD workflows, generate a Dockerfile, configure deployment, produce `catalog-info.yaml`, and register the Component in the Software Catalog.

A template is a contract between the Platform team and its users. Developers supply parameters through the form; the template turns those parameters into runnable code and configuration. If a template changes without a compatibility policy, a new run might produce a different structure than before, an action might stop accepting old inputs, or a new pipeline might require a runtime that application teams do not yet support.

Template versioning helps the organization answer:

- Which version of the golden path are users picking?
- Which changes are backward-compatible and which force users to migrate?
- Which Backstage, action, and runtime versions does the new template support?
- Are services created from an old template automatically updated?
- When retiring an old template, how do we give users time to migrate?

**Lesson objective:** establish a controlled versioning strategy, define compatibility commitments for forms/actions/generated source code, release new versions alongside older ones, test before publishing, and manage deprecation with a clear roadmap.

## 2. Distinguishing Version Types in Backstage

Before designing versioning, separate concepts that are easily confused:

| Concept | Example | Meaning |
| --- | --- | --- |
| Template API version | `scaffolder.backstage.io/v1beta3` | Schema/contract version Scaffolder uses to parse the Template entity |
| Template EntityRef | `template:default/nodejs-service-v2` | Entity identifier in the Software Catalog |
| Template release version | `2.1.0` | Version managed by the organization under policy, e.g., SemVer |
| Template lifecycle | `experimental`, `production`, `deprecated` | Usage stage, not a version number |
| Template type | `service`, `website`, `library` | Kind of artifact the template produces |
| Backstage release | `1.x.y` | Version of the Backstage platform |
| Action package/version | Version of package containing custom actions | Implementation version of actions invoked by the template |

Example:

~~~yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: nodejs-service-v2
  title: Node.js Service
spec:
  type: service
  lifecycle: production
~~~

In this example:

- `apiVersion` selects the Scaffolder Template schema.
- `metadata.name` contributes to the template's EntityRef.
- `spec.type` describes the kind of Component created.
- `spec.lifecycle` describes its usage stage.

None of these four fields automatically conveys release `2.1.0`.

### 2.1. Backstage Does Not Provide a Standard SemVer Field for Template Entities

The current Template schema `scaffolder.backstage.io/v1beta3` includes fields such as `spec.owner`, `spec.type`, `spec.lifecycle`, `spec.parameters`, `spec.steps`, `spec.output`, `spec.secrets`, and `spec.presentation`. The standard schema does not define `spec.version` as a release version manager for templates.

Therefore, if your organization needs SemVer, you must establish a convention for storing and publishing versions. One simple approach uses annotations under your organization's namespace:

~~~yaml
metadata:
  annotations:
    acme.org/template-version: '2.1.0'
    acme.org/template-channel: stable
    acme.org/compatibility-contract: node-service-v2
~~~

These annotations are an internal convention, not a built-in Backstage versioning feature. The Catalog stores metadata; comparing versions, checking compatibility, generating release notes, or blocking outdated versions must be built into the organization's release process.

### 2.2. EntityRef Is Not a Release Version

An EntityRef is formed from kind, namespace, and name:

~~~text
template:default/nodejs-service-v2
~~~

If template contents change while keeping the same `metadata.name`, the Catalog still treats it as the same logical entity. An EntityRef alone does not indicate which release a user ran.

Conversely, you can create separate EntityRefs for major versions:

~~~text
template:default/nodejs-service-v1
template:default/nodejs-service-v2
~~~

This approach lets v1 and v2 coexist in the Catalog so users can continue creating services under the old contract during the migration window.

## 3. Defining a Template's Compatibility Contract

A template is more than a single YAML file. The contract with users spans multiple layers:

| Contract Layer | Components | Potentially Breaking Changes |
| --- | --- | --- |
| Identity | EntityRef, template name, and location | Renaming the template breaks refs used by bookmarks or integrations |
| Form parameters | Field names, types, `required`, `enum`, `default`, validation | Renaming fields, changing types, or adding required fields |
| Templating expressions | `${{ parameters.* }}`, `${{ steps.*.output.* }}`, filters | Renaming outputs/actions or changing data types |
| Action contract | Action ID, input schema, output schema | Removing actions, changing required inputs, or altering outputs consumed by templates |
| Generated repository | Folders, files, modules, packages, APIs | Restructuring so existing scripts or workflows fail |
| Runtime | Node.js, Java, Python, base image, framework | Upgrading runtime so older apps fail to build |
| CI/CD | Workflows, pipeline variables, deployment stages | Renaming secrets/variables or altering release conditions |
| Catalog metadata | EntityRef, owner, tags, annotations, relations | Changing conventions so the Catalog fails to recognize entities or owners |
| Security | Secrets, credentials, permissions, action allowlists | Loosening permissions, changing token provisioning, or leaking secrets |
| Platform compatibility | Backstage API version, Scaffolder actions, custom field extensions | Template calling actions/extensions missing from the current backend |

A template can remain valid YAML while still breaking the generated repository's contract. Compatibility testing must therefore cover the template definition, action implementations, and generated artifacts.

### 3.1. Form Parameter Contract

Suppose template v1 requires:

~~~yaml
parameters:
  - title: Service information
    required:
      - name
      - owner
    properties:
      name:
        type: string
        title: Service name
      owner:
        type: string
        title: Owner
~~~

If v2 adds an optional field:

~~~yaml
      description:
        type: string
        title: Description
        default: ''
~~~

this change is usually backward-compatible because existing callers do not have to supply extra inputs.

If v2 adds `runtimeVersion` to `required` without a default or conversion mechanism, the template may reject legacy input payloads. That is a potentially breaking change.

Practical rules:

- Preserve names and types of published fields.
- Add new fields as optional whenever possible.
- Supply sensible defaults to reduce new input burdens.
- Do not change the meaning of a field while keeping its name.
- When renaming/retyping is unavoidable, publish a new major version and document the mapping.

### 3.2. Action Contract

Each step references an action by ID and passes inputs:

~~~yaml
steps:
  - id: publish
    name: Publish repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}
      defaultBranch: main
~~~

The template depends on:

- Whether action ID `publish:github` is registered.
- Whether inputs `repoUrl` and `defaultBranch` conform to its schema.
- Whether outputs used by later steps still exist with the right type.

For instance, the Catalog registration step may rely on the publish step's output:

~~~yaml
  - id: register
    name: Register in Catalog
    action: catalog:register
    input:
      repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
      catalogInfoPath: /catalog-info.yaml
~~~

If a custom action renames output `repoContentsUrl` to `repositoryContentsUrl` without maintaining an alias or migration path, templates consuming the old output will break. Version action contracts alongside template contracts.

## 4. Applying SemVer to Template Releases

Backstage does not enforce SemVer on templates automatically. Organizations can adopt SemVer conventions so users understand change impact:

~~~text
MAJOR.MINOR.PATCH
2.1.3
│ │ │
│ │ └─ Bug fix without changing the published contract
│ └─── Backward-compatible addition
└───── Incompatible change
~~~

### 4.1. MAJOR

Bump major when a change forces users or systems relying on the old contract to adapt:

- Removing or renaming a published parameter.
- Changing data types or turning an optional field into required.
- Removing an action, changing an action ID, or making incompatible input/output changes.
- Restructuring generated repositories such that existing scripts/CI fail.
- Changing runtime/framework in ways incompatible with older workloads.
- Changing owner, permissions, or credential provisioning so old workflows require reconfiguration.

Example: `nodejs-service 1.x` scaffolds Node.js 20 apps with npm; `2.0.0` switches to Node.js 24, pnpm, and a new deployment workflow requiring pipeline updates.

### 4.2. MINOR

Bump minor when adding capabilities while existing users can continue using the old contract:

- Adding an optional parameter with a default.
- Adding documentation files or extra verification workflows without breaking existing builds.
- Adding safe opt-in observability or health check options.
- Adding new output links without removing existing outputs.
- Adding an optional action or conditional step.

Example: from `1.3.0` to `1.4.0`, the template adds an option to enable OpenTelemetry while preserving prior default behavior.

### 4.3. PATCH

Bump patch for bug fixes that do not alter the published contract:

- Fixing an incorrect generated file path.
- Fixing variable escaping or template content typos.
- Correcting inaccurate README text.
- Fixing a CI config bug without altering interfaces or input requirements.

If a fix alters behavior users depend on, re-evaluate compatibility impact instead of treating it as a patch by default.

### 4.4. Example Changelog

~~~markdown
# Node.js Service Template

## 2.0.0
- BREAKING: Changed default runtime from Node.js 20 to Node.js 24.
- BREAKING: Switched package manager from npm to pnpm.
- Replaced deploy pipeline with Platform v2 standard.
- Added migration guide from v1.

## 1.4.0
- Added option to enable OpenTelemetry, disabled by default.
- Added dependency check workflow.

## 1.3.1
- Fixed environment variable bug in Dockerfile.
- No changes to parameters or output contract.
~~~

## 5. Choosing Release Strategies and EntityRefs

Three approaches are common. They can be combined depending on template count and reproducibility needs.

### 5.1. Single EntityRef for a Stable Channel

Example:

~~~text
template:default/nodejs-service
~~~

The EntityRef stays stable; the Platform team updates contents across releases `1.3.0`, `1.4.0`, `1.4.1`. Annotations record the published release.

Pros:

- Clean template catalog list.
- Users always see the current stable version.
- Easy for Platform teams to roll out patches.

Cons:

- The same ref can execute different contents over time.
- Harder to reproduce exact old templates unless sources are pinned.
- Users must record the release version at creation time.

Suitable when the organization wants one default golden path and accepts frequent minor/patch updates.

### 5.2. Separate EntityRef per Major Version

Example:

~~~text
template:default/nodejs-service-v1
template:default/nodejs-service-v2
~~~

Each major version has its own descriptor, source, and contract. Minor/patch updates can occur within the same major if kept backward-compatible per policy.

Pros:

- Users can continue picking the older major version during migration.
- Breaking changes do not silently alter forms or artifacts on the old ref.
- Easy to announce deprecation schedules per major version.

Cons:

- More Template entities in the Catalog.
- Platform team must maintain multiple versions in parallel.
- Requires a cleanup process once support windows end.

Often the right choice for critical golden paths such as production services, deployments, or data pipelines.

### 5.3. Immutable EntityRef per Release

When strict reproducibility is needed, create a ref for every release:

~~~text
template:default/nodejs-service-v1-3-0
template:default/nodejs-service-v1-4-0
template:default/nodejs-service-v2-0-0
~~~

Each entity points to an immutable Git tag or commit. This is straightforward to audit and reproduce, though entity counts grow rapidly. Useful for templates with strict compliance controls or major migrations.

### 5.4. Strategy Selection Matrix

| Need | Strategy |
| --- | --- |
| Always use latest stable release | One stable ref |
| Maintain two major versions during migration | One ref per major version |
| Reproduce exact contents of any release | Immutable ref per release or record Git commit SHA |
| Experimental template for Platform team | Separate ref tagged `experimental` |
| Retired template | Keep ref through deprecation window, then retire per policy |

## 6. Attaching Version and Source Provenance to Templates

Example Template release `2.1.0`:

~~~yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: nodejs-service-v2
  namespace: default
  title: Node.js Service
  description: Create a Node.js service following Platform Golden Path v2
  tags:
    - golden-path
    - nodejs
    - stable
  annotations:
    acme.org/template-version: '2.1.0'
    acme.org/template-channel: stable
    acme.org/compatibility-contract: node-service-v2
spec:
  owner: group:default/platform-engineering
  type: service
  lifecycle: production
  parameters:
    - title: Service information
      required:
        - name
        - owner
        - repoUrl
      properties:
        name:
          type: string
          title: Service name
          pattern: '^[a-z][a-z0-9-]{2,38}$'
        owner:
          type: string
          title: Owner
          ui:field: OwnerPicker
          ui:options:
            allowedKinds:
              - Group
        repoUrl:
          type: string
          title: GitHub repository
          ui:field: RepoUrlPicker
          ui:options:
            allowedHosts:
              - github.com
  steps:
    - id: fetch
      name: Fetch service skeleton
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
    - id: register
      name: Register Component
      action: catalog:register
      input:
        repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
        catalogInfoPath: /catalog-info.yaml
~~~

This example focuses on version metadata and contract structure; fill in parameters, action inputs, and GitHub config matching your organization's backend. Annotations `acme.org/template-version` and `acme.org/compatibility-contract` are self-managed conventions.

### 6.1. Pinning Source to a Git Tag or Commit

Avoid pointing a published release at the `main` branch if reproducibility is required. Register the location by Git tag:

~~~yaml
catalog:
  locations:
    - type: url
      target: https://github.com/acme/backstage-templates/blob/v2.1.0/nodejs-service/template.yaml
      rules:
        - allow: [Template]
~~~

The `v2.1.0` tag should be protected via repository policies. For high-audit environments, record the commit SHA in the release manifest or annotation so the exact released content can always be traced.

When a template is updated, the Catalog may need a Location refresh to read the new descriptor. Never move an already published tag to point to different content; create a new release tag instead.

### 6.2. Recording Template Version in Generated Repositories

Templates should write provenance into `catalog-info.yaml` or a manifest file so operators know which template produced the repository:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-service
  annotations:
    acme.org/scaffolded-from-template: template:default/nodejs-service-v2
    acme.org/scaffolded-with-version: '2.1.0'
    acme.org/template-contract: node-service-v2
spec:
  type: service
  lifecycle: production
  owner: group:default/team-payments
~~~

The `acme.org/*` annotations are organization-defined metadata, not default Catalog relation/version fields. They help trace scaffolding provenance and assist migration campaigns. Never write tokens, secrets, or personal info into provenance.

## 7. Compatibility Commitments to Users

A template release should publish at minimum:

| Item | Commitment to State |
| --- | --- |
| Name and EntityRef | Which template users pick and whether the ref is stable |
| Release version | SemVer or internal versioning convention |
| Template API version | `scaffolder.backstage.io/v1beta3` or matching schema version |
| Backstage compatibility | Tested range of Backstage/Scaffolder versions |
| Action dependencies | Required action IDs and modules/packages |
| Input contract | Required/optional fields, defaults, and enums |
| Generated artifact | Runtime, package manager, directory layout, and CI/CD |
| Security contract | Credentials, secrets, permissions, and repo creation privileges |
| Support window | Support duration and planned deprecation date |
| Migration path | Upgrade guide and handling for already-created repositories |

### 7.1. Template API Version Differs from Template Release

`apiVersion: scaffolder.backstage.io/v1beta3` tells Backstage how to parse the Template entity. It is not version `3.0.0` of your golden path.

When upgrading the schema/API version:

- Read the Backstage/Scaffolder migration guide.
- Check changes to parameters, steps, expressions, and actions.
- Verify the current plugin/backend supports the new API version.
- Do not change `apiVersion` merely to signify a template release.

Template v1.4.0 and v2.1.0 can both use `scaffolder.backstage.io/v1beta3`.

### 7.2. Backstage Releases and Package Compatibility

Backstage maintains separate release lines and package versioning; an individual package version does not necessarily match the overall Backstage version. Templates also depend on Scaffolder actions and custom field extensions registered in the backend.

Main Backstage project release numbers follow `major.minor.patch`, yet the overall project release policy does not strictly follow SemVer: a minor release may still introduce breaking changes. Individual packages are versioned with SemVer and maintain separate changelogs. Therefore, when publishing a compatibility matrix, specify the tested Backstage release, package/action versions, and API contracts; do not assume Backstage minor upgrades are always non-breaking.

Release manifests should note:

- Tested Backstage release.
- Versions of key Scaffolder/action packages.
- Required custom actions and their schemas.
- Node.js/runtime version of generated applications.

Do not promise a template works on every Backstage version merely because the YAML uses `v1beta3`. Test the exact plugin/action combination your environment deploys.

## 8. Compatible vs. Incompatible Changes

| Change | Suggested Level | Notes |
| --- | --- | --- |
| Add optional parameter with default | MINOR | Existing users can still run |
| Add docs or tests without altering build | MINOR/PATCH | Depends on whether contract expands or just fixes bugs |
| Fix template expression bug | PATCH | If published outputs do not change |
| Rename parameter | MAJOR | Legacy forms and expressions break |
| Change type `string` to `number` | MAJOR | Inputs and template expressions need updates |
| Make optional field required | MAJOR | Existing users lack required value |
| Remove action or rename action ID | MAJOR | Existing steps fail to run |
| Rename output used by later steps | MAJOR | Must keep alias or bump major |
| Change Node.js runtime | Depends on scope | MAJOR if existing apps lose compatibility |
| Add security scan step needing no new input | MINOR | If pipeline stays intact and errors are clear |
| Switch credentials from integration token to user token | Potentially MAJOR | Impacts permissions and operations |
| Change repository default branch | Depends on contract | MAJOR if automation relies on old name |

Not all file edits carry the same impact. Assess based on actual effects on forms, actions, generated repositories, runtimes, and operations.

## 9. Deprecation and Migration Between Versions

When releasing a new major version, maintain the previous version in parallel for a transition period. Example:

~~~yaml
# Template v1 kept during migration window
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: nodejs-service-v1
  title: Node.js Service (v1 - Legacy)
  description: Legacy version. Please migrate to Node.js Service v2 before 2027-06-30.
  tags:
    - nodejs
    - deprecated
spec:
  owner: group:default/platform-engineering
  type: service
  lifecycle: deprecated
  parameters:
    # Keep old contract during support window
    - title: Service information
      required:
        - name
      properties:
        name:
          type: string
~~~

`spec.lifecycle: deprecated` and the `deprecated` tag signal to users that the template is being retired. They do not automatically block task execution or remove the Template entity from the Catalog.

### 9.1. Deprecation Roadmap

A roadmap should define explicit milestones:

| Phase | Action |
| --- | --- |
| Announcement | Publish new major version, breaking changes, owner, and end-of-support date |
| Migration available | Release v2 with upgrade guides and migration examples |
| Deprecation | Mark v1 as `deprecated` while keeping it runnable during the announced window |
| Restricted | Optionally restrict new usage or require approval for v1 via Permission Policy |
| Retirement | Stop accepting new tasks and remove location/entity per announced process |

Do not delete v1 immediately when v2 launches. Teams need lead time to upgrade pipelines, runtimes, or operational processes.

### 9.2. Hiding Deprecated Templates from the Default List

The Scaffolder frontend can filter or group templates by tag/lifecycle. Legacy JSX frontend example:

~~~tsx
<ScaffolderPage
  templateFilter={entity =>
    !entity?.metadata?.tags?.includes('deprecated')
  }
/>
~~~

In the New Frontend System, you can configure `templateFilter` on the `sub-page:scaffolder/templates` extension using an entity predicate query. Exact configuration depends on your frontend system.

Note: hiding templates in the list is purely UI behavior. Users can still call the API or navigate via direct URLs if the backend permits it. To block running v1, use the Scaffolder Permission Framework to restrict task creation, template parameters/steps/actions, and related permissions, then retire the template source.

### 9.3. Migration Guide

A v1-to-v2 migration guide should include:

1. Old parameters and their v2 counterparts.
2. Renamed/retyped fields and replacement values.
3. Changed action IDs and newly required modules.
4. Changed files/paths in generated repositories.
5. Runtime, package manager, and CI/CD variables needing updates.
6. How to transition owner, secrets, and permissions.
7. How to test before merging migrations.
8. How to roll back if pipelines or deployments fail.

A new template does not automatically update previously generated repositories. Bringing existing services up to the new baseline requires a dedicated workflow such as pull request automation, codemods, Renovate, upgrade workflows, or controlled migration scripts.

## 10. Tracking Which Template Created Which Entity

To manage long-term compatibility, you need to know which template and release produced each repository/service. You can:

- Write the EntityRef and release version into annotations in `catalog-info.yaml`.
- Generate a `platform-template.yaml` file in the repository recording provenance and contract version.
- Include the template version in commit messages or a release manifest.
- Use Scaffolder audit events/task metadata if configured by your organization.
- Maintain inventory reports grouping repositories by template version to plan migrations.

Example custom manifest:

~~~yaml
template:
  ref: template:default/nodejs-service-v2
  version: 2.1.0
  contract: node-service-v2
  source:
    repository: https://github.com/acme/backstage-templates
    tag: v2.1.0
    commit: 7f4a1d2
generated:
  runtime:
    node: '24'
    packageManager: pnpm
~~~

This manifest is an organization-defined file, not a mandatory Backstage standard. It enables inventory tools to identify which release scaffolded a repository and target teams needing migration on major releases.

## 11. Testing Templates Before Release

Every template release requires validating YAML, forms, actions, and generated repositories.

### 11.1. Validate the Descriptor

Check:

- `apiVersion` is supported by current Scaffolder.
- `kind: Template` and `metadata.name` are valid.
- `spec.type`, `spec.owner`, `spec.parameters`, and `spec.steps` conform to schema.
- All action IDs are registered in the backend.
- Expressions reference valid parameters and step outputs.
- Secrets are declared under an appropriate schema.

### 11.2. Use Template Editor and Dry Run

Scaffolder's Template Editor lets you load a template directory, edit the form, preview it, and run dry-run to inspect generated files and per-action logs. The default route is usually `/create/edit`.

Dry-run simulates only actions that support it. Custom actions must declare `supportsDryRun: true` and handle `ctx.isDryRun` so they avoid real side effects during testing. Never treat a successful dry-run as proof that real publish/deploy runs will succeed.

### 11.3. Test Action Contracts

For custom actions, test:

- Valid and invalid inputs.
- Output schemas and output keys consumed by templates.
- Errors from Git providers, registries, or external APIs.
- Retry/cancellation behavior if the action has side effects.
- Idempotency if Scaffolder task recovery/retry re-invokes the action.
- Dry-run creating no real repositories, secrets, or resources.

### 11.4. Test Generated Artifacts

After running the template in staging:

1. Build generated source code.
2. Run unit/integration tests.
3. Run linting and dependency/security scans.
4. Check Dockerfile and image build.
5. Run the CI workflow.
6. Verify deployment manifests and health checks.
7. Verify `catalog-info.yaml` and owner/entity registration.
8. Confirm no secrets appear in the repository or task logs.

### 11.5. Compatibility Matrix

Example release matrix:

| Template Release | Tested Backstage/Scaffolder | Action Contract | Generated Runtime | Status |
| --- | --- | --- | --- | --- |
| `1.4.x` | Backstage 1.5x, matching Scaffolder | `publish:github` schema v1 | Node.js 20 | Maintenance |
| `2.0.x` | Backstage 1.5x+ per CI | `publish:github` schema v1, platform action v2 | Node.js 24, pnpm | Stable |
| `3.0.0-rc.1` | Backstage next in staging | Platform action v3 | Node.js 24, pnpm | Preview |

Values in this table illustrate formatting only; substitute versions actually tested in your CI. Never advertise compatibility broader than CI evidence supports.

## 12. Security Controls During Template Releases

Templates can run actions that create repositories, alter configurations, open pull requests, or call system APIs. Versioning must also keep the security contract stable:

- Never put tokens/secrets in skeletons or default parameters.
- Use secret schemas to declare required secrets; never display secrets in form outputs or task logs.
- Limit registered actions and the privileges those actions can exercise.
- Enforce permissions for task creation, task read/cancel, template parameters, steps, and actions.
- Use SCM user credentials or integration credentials per org policy; avoid overly broad default permissions.
- Validate target repository, namespace, and environment before executing publish/deploy.
- When a new release alters the credential model, treat it as a contract change and publish migration guidance.

Template tags such as `experimental`, `stable`, or `deprecated` only help categorize/display templates. They do not replace the Permission Framework and are not a security boundary.

## 13. Operating Releases in DEVOPS_BACKSTAGE

A practical release workflow:

~~~mermaid
flowchart TD
    D["Propose template change"] --> C["Classify contract impact"]
    C --> V{"Breaking change?"}
    V -->|No| M["Bump MINOR/PATCH"]
    V -->|Yes| N["Create new major EntityRef"]
    M --> T["Validate + unit/dry-run"]
    N --> T
    T --> I["Integration test and artifact build"]
    I --> R{"All checks pass?"}
    R -->|No| F["Fix issues / keep old release"]
    R -->|Yes| G["Create immutable Git tag & changelog"]
    G --> P["Publish/refresh Catalog Template"]
    P --> O["Notify owners and users"]
    O --> W["Monitor tasks and created repositories"]
    W --> X["Deprecate/retire old version on schedule"]
~~~

### 13.1. Release Checklist

- [ ] Template has an accountable owner.
- [ ] Release version and compatibility contract are recorded.
- [ ] EntityRef and Git source tag/commit are identified.
- [ ] Changelog details added, changed, fixed, and breaking changes.
- [ ] Form parameters have no unintended changes.
- [ ] Action IDs, input/output schemas, and custom fields have been verified.
- [ ] Dry-run and integration tests are complete.
- [ ] Generated artifacts build/test/deploy in staging.
- [ ] Security/permissions/secret handling have been reviewed.
- [ ] Catalog location is refreshed and the template displays accurately.
- [ ] Generated repositories record template provenance.
- [ ] Rollback, support window, and deprecation plans exist if needed.

## 14. Common Errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Old template vanishes after publishing new version | Same EntityRef overwritten or old location removed | Use separate EntityRefs for major versions needing parallel support |
| Template displays wrong version | Annotations not updated alongside Git tag | Generate release manifest and check metadata in CI |
| Users cannot run template after Backstage upgrade | API version/action/custom field incompatibility | Check Backstage/Scaffolder compatibility matrix and migrate |
| New template does not appear in Catalog | Location not refreshed or Catalog failed ingestion | Refresh Location and inspect processing errors |
| Template v2 breaks old repositories | Assuming templates auto-update previously scaffolded repos | Use dedicated PR automation/codemods/migration workflows |
| Form rejects old inputs | Parameter renamed, retyped, or made required | Keep alias/default or publish new major version |
| Step fails after changing custom action | Incompatible action ID/input/output | Preserve old contract or version the action |
| UI hides deprecated template yet API still executes it | Filtered only in frontend | Use Scaffolder Permission Framework and retire source per policy |
| Dry-run causes side effects | Custom action ignores `ctx.isDryRun` | Implement `supportsDryRun` and test action |
| Cannot trace which template created a service | Missing release provenance | Add provenance annotations/manifest to output repositories |

## 15. Design Principles for DEVOPS_BACKSTAGE

1. **Separate schema version from release version:** `apiVersion` is the format; SemVer is an organizational convention.
2. **Keep EntityRefs intentionally stable:** use separate refs for major versions when running in parallel.
3. **Define compatibility contracts:** forms, actions, generated repositories, runtimes, CI/CD, and security all belong to the contract.
4. **Do not break published inputs:** add optional fields with defaults before introducing required fields.
5. **Version action contracts:** keep action IDs and outputs consumed by templates stable.
6. **Pin release sources:** use immutable Git tags/commits for reproducibility.
7. **Record provenance:** output repositories should record template ref, release version, and contract.
8. **Test artifacts, not just YAML:** build, test, scan, and deploy generated repositories.
9. **Deprecate with a timeline:** run new versions in parallel with migration guides and retirement dates.
10. **Do not confuse UI filters with authorization:** permissions must be enforced on the backend.
11. **Do not expect templates to upgrade legacy code:** use dedicated migration/PR automation.
12. **Publish only tested compatibility ranges:** never claim Backstage/action compatibility unverified by CI.

## 16. Guided Practical Exercise

Suppose DEVOPS_BACKSTAGE has template `nodejs-service-v1` creating services with Node.js 20, npm, and GitHub Actions. The Platform team wants to release v2 using Node.js 24, pnpm, OpenTelemetry, and a new standardized deploy pipeline.

Perform the following:

1. Record the current EntityRef, Git source, release version, and contract of v1.
2. Identify parameters/actions/outputs and generated files that users depend on.
3. Classify changes: determine whether runtime, package manager, and pipeline are breaking changes.
4. Create Template entity `nodejs-service-v2` at release `2.0.0`, keeping v1 active in parallel.
5. Pin v1/v2 to matching Git tags and add version/compatibility contract annotations.
6. Add provenance to `catalog-info.yaml` in generated repositories.
7. Use Template Editor/dry-run to validate forms and output files.
8. Run integration tests publishing to a test organization, building, and deploying to staging.
9. Write a changelog and migration guide for repositories created from v1.
10. Mark v1 as deprecated, publish a support window, and track teams still using v1.
11. Apply permission policies if needed to restrict new project creation from v1 prior to retirement.
12. Build a workflow opening pull requests to upgrade Node.js, package manager, and CI for existing repositories.

**Expected outcome:** learners can design a versioning strategy for Software Templates, separate Template API versions from release versions, classify breaking changes, publish compatibility commitments, operate multiple versions in parallel, and build safe deprecation/migration paths for users.

## References

- [Backstage – Software Templates Overview](https://backstage.io/docs/features/software-templates/)
- [Backstage – Adding your own Templates](https://backstage.io/docs/features/software-templates/adding-templates/)
- [Backstage – Writing Templates](https://backstage.io/docs/features/software-templates/writing-templates/)
- [Backstage – Template Entity API](https://backstage.io/api/stable/interfaces/_backstage_plugin-scaffolder-common.index.TemplateEntityV1beta3.html)
- [Backstage – Software Template Configuration](https://backstage.io/docs/features/software-templates/configuration/)
- [Backstage – Dry Run Testing](https://backstage.io/docs/features/software-templates/dry-run-testing/)
- [Backstage – Authorizing Scaffolder Template Details](https://backstage.io/docs/features/software-templates/authorizing-scaffolder-template-details/)
- [Backstage – Catalog Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Backstage – Release and Versioning Policy](https://backstage.io/docs/overview/versioning-policy/)
