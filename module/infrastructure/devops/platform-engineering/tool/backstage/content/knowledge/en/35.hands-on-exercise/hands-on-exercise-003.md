# Automatically Ingesting Catalog from a Repository and Verifying Metadata Updates

> **Chapter:** Hands-on Exercise  
> **Module:** **DEVOPS_BACKSTAGE** — building a developer portal with Backstage, combining Software Catalog, ownership metadata, Software Templates, and TechDocs into a self-service experience. This hands-on exercise focuses on bringing service metadata from a repository into the Software Catalog automatically, then updating the repository and verifying that the portal accurately reflects the change.

## 1. Objectives and Expected Outcomes

In this exercise, you configure Backstage to automatically discover repositories in a GitHub organization containing a **catalog-info.yaml** file, register the entity in the Software Catalog, and test the synchronization cycle when metadata changes.

After completing this exercise, you will be able to:

1. Explain the roles of an entity descriptor, Catalog Location, provider, and catalog processor.
2. Create a `catalog-info.yaml` file describing a Component with owner, system, lifecycle, and annotations.
3. Configure GitHub integration and the GitHub discovery provider to automatically detect repositories.
4. Register the provider in the Catalog backend and restrict which repositories are scanned.
5. Inspect the entity, source location, ownership relation, and metadata in the Backstage UI.
6. Modify metadata in the repository, wait for synchronization, and verify that the portal updates.
7. Diagnose credential, branch/path, schema, owner reference, schedule, and duplicate entity errors.
8. Apply least-privilege access and a safe review process for metadata sources.

**Final outcome:** The Component **orders-api** appears in the Software Catalog from a repository detected by the provider. When `catalog-info.yaml` is updated on the configured branch, the new metadata fields are reflected on the corresponding entity without needing to re-import the entity manually.

## 2. Operating Model

The Software Catalog stores entities describing software and relationships between them. An entity is typically declared via a YAML descriptor placed in a source repository. With the GitHub discovery provider, Backstage periodically finds matching repositories in the organization, detects catalog descriptor files, and adds the corresponding locations into the Catalog.

General flow:

~~~mermaid
flowchart TD
    A["GitHub organization"] --> B["Repository discovery provider"]
    B --> C["Find catalog-info.yaml"]
    C --> D["Catalog Location"]
    D --> E["Catalog processing"]
    E --> F["Validate descriptor"]
    F --> G["Resolve entity references"]
    G --> H["Software Catalog"]
    H --> I["Backstage UI / API"]
    J["Commit metadata update"] --> A
    I --> K["Verify updated fields and relations"]
    K --> H
~~~

Each component has a distinct responsibility:

| Component | Role |
|---|---|
| catalog-info.yaml | Declares the entity and metadata in the repository |
| GitHub integration | Provides connectivity to the GitHub API and credentials |
| GitHub discovery provider | Finds matching repositories and creates/updates catalog locations |
| Catalog Location | Points to the descriptor source that the Catalog needs to read |
| Catalog processor | Reads, validates, normalizes descriptors, and resolves references |
| Software Catalog | Stores entities along with processed relations |
| Backstage UI | Displays entities, owners, systems, sources, and metadata |

Distinguish between **repository discovery** and **entity processing**. Discovery finds repositories and descriptor sources; Catalog processing reads the YAML content at the location and updates the entity. A new repository may have to wait for a discovery cycle, whereas a known location can be refreshed to read updated content.

## 3. Preparing the Lab Environment

### 3.1. Requirements

- A working Backstage app with the Catalog backend.
- A GitHub organization for the lab.
- A repository in the organization, for example **orders-api**, readable by the Backstage backend.
- An agreed default or release branch, for example **main**.
- A GitHub token or GitHub App credential with minimal permissions to read organization/repository metadata and descriptor contents.
- An existing Group entity in the Catalog to serve as owner, for example **group:default/platform-team**.
- Access to the Backstage UI and backend logs.

Use a test or approved repository. Do not put tokens, passwords, private keys, or sensitive production data into Git.

### 3.2. Defining Lab Information

| Information | Example Value |
|---|---|
| GitHub host | github.com |
| Organization | acme-platform |
| Repository | orders-api |
| Catalog descriptor path | /catalog-info.yaml |
| Branch | main |
| Component name | orders-api |
| Initial owner | group:default/platform-team |
| System | commerce |

Replace the example values with real values in your lab environment. The repository name in the GitHub URL can retain its SCM casing; the entity's `metadata.name` should use lowercase letters and hyphens according to Catalog naming conventions.

### 3.3. Checking the Group Owner

The Catalog needs to resolve the entity reference in `spec.owner`. Open the Catalog and search for **Group:default/platform-team**.

If the Group does not exist yet, create or sync the Group from a managed identity/organization source before testing the Component. Do not use an owner reference that exists only as a string without a corresponding entity.

## 4. Creating the Entity Descriptor in the Repository

At the root of the `orders-api` repository, create the file `catalog-info.yaml`:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
  title: Orders API
  description: API managing order lifecycles for the commerce platform.
  tags:
    - java
    - commerce
    - backend
  annotations:
    github.com/project-slug: acme-platform/orders-api
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/platform-team
  system: commerce
~~~

The `backstage.io/techdocs-ref` annotation is optional and should only be kept when the repository has a valid TechDocs structure, such as `mkdocs.yml` and corresponding documentation. This exercise focuses on the Catalog; if TechDocs is not prepared yet, you may omit that annotation.

### 4.1. Field Meanings

| Field | Meaning | Verification |
|---|---|---|
| apiVersion | Entity schema version | Has a value supported by Backstage |
| kind | Entity type | `Component` for the service in the example |
| metadata.name | Stable entity identifier | Forms entity ref `component:default/orders-api` |
| metadata.title | Display name | Appears on the Catalog page |
| metadata.description | Functional description | Appears in listings and detail page |
| metadata.tags | Classification labels | Used for searching/filtering |
| metadata.annotations | Tool integration metadata | Links repository or TechDocs |
| spec.type | Component classification | `service` in the example |
| spec.lifecycle | Lifecycle stage | `production` in the example |
| spec.owner | Responsible entity | Reference to an existing Group/User |
| spec.system | System the Component belongs to | Reference to an existing System |

`metadata.name` is part of the identity. If this field is changed, the Catalog may treat it as a different entity rather than a normal metadata update. In this hands-on exercise, keep `metadata.name` as `orders-api`.

### 4.2. Checking YAML Before Committing

- Indent with spaces, do not use tabs.
- `apiVersion`, `kind`, and `metadata.name` are present.
- `spec.owner` points to an existing Group/User.
- `spec.system` points to an existing System if declared.
- Annotations use the correct keys and repository slug.
- Contains no tokens or secrets.
- No two descriptors unintentionally produce the same entity ref.

Commit the file to the chosen branch. Example:

~~~bash
git add catalog-info.yaml
git commit -m "Add Backstage catalog metadata for orders-api"
git push origin main
~~~

If the branch used in the configuration is not `main`, adjust the command and configuration consistently.

## 5. Installing and Registering the GitHub Discovery Provider

The Backstage backend requires the GitHub Catalog provider module compatible with the Backstage version in use.

### 5.1. Adding the Package

In a Backstage structure using a separate backend package, add the module to `packages/backend`:

~~~bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-github
~~~

Use the repository's package manager and dependency management process. Keep versions compatible with current Backstage packages; do not upgrade all of Backstage on your own during the lab.

### 5.2. Registering the Module in the Backend

With the new backend system, open `packages/backend/src/index.ts` and add the module:

~~~ts
backend.add(import('@backstage/plugin-catalog-backend-module-github'));
~~~

Place the registration line alongside other backend modules. Do not register the same module twice if the project already has it registered.

If the project uses the legacy backend, the way providers are registered differs depending on the Catalog backend structure and version. Follow the guide for your exact project version; do not mix new backend syntax with legacy backend syntax.

### 5.3. Verifying the Module Is Loaded

Restart the backend according to the project's development process and check startup logs. If the module is not loaded, the `github` provider will not run even if the YAML configuration file is valid.

Do not confuse GitHub integration with the discovery provider: integration configures connectivity/credentials; the discovery provider performs the repository search.

## 6. Configuring GitHub Integration and Credentials

In `app-config.yaml` or the corresponding environment configuration, add the GitHub integration:

~~~yaml
integrations:
  github:
    - host: github.com
      token: TOKEN_FROM_SECRET_ENV
~~~

`TOKEN_FROM_SECRET_ENV` is a placeholder. In real configuration, reference an environment variable/secret store using Backstage's configuration mechanism, such as the `GITHUB_TOKEN` environment variable. Set the secret in a secret manager or the backend runtime environment. Do not commit real token values into `app-config.yaml`, Docker images, logs, or the repository.

### 6.1. Required GitHub Permissions

Grant least-privilege permissions for the provider to read the organization and repositories it needs to discover. With a fine-grained token/GitHub App, it typically needs read access to repository metadata and contents, along with read access to organization/repository listings corresponding to how the provider is configured. For private repositories, permissions must cover the target repositories.

Do not use a token with write access to source repositories if the provider only needs discovery/read. Follow the GitHub organization policy and your organization's credential issuance process.

### 6.2. GitHub Enterprise

If using GitHub Enterprise, the configured `host` must match the actual hostname and the provider must point to the correct integration. Do not use `github.com` for repositories on a private host.

## 7. Configuring Automatic Repository Discovery

Add the provider config to `app-config.yaml`:

~~~yaml
catalog:
  providers:
    github:
      production:
        organization: acme-platform
        catalogPath: /catalog-info.yaml
        filters:
          branch: main
          repository: '.*'
        schedule:
          frequency:
            minutes: 30
          timeout:
            minutes: 3
          initialDelay:
            seconds: 15
~~~

`production` is a project-chosen provider ID; another name can be chosen as long as it is consistent. This example instructs the provider to scan repositories in the `acme-platform` organization, look for the file at the root of the `main` branch, and run on a schedule.

### 7.1. Restricting Discovered Repositories

The expression `repository: '.*'` can match all repositories meeting the other conditions. In real environments, restrict it with an appropriate pattern or policy, for example scanning only repositories prefixed with `service-` or a managed group of repositories. Check the filter syntax of the installed provider version before using complex expressions.

Example filtering repositories prefixed with `service-`:

~~~yaml
filters:
  branch: main
  repository: '^service-.*'
~~~

If the repository is named `orders-api`, the pattern above will not match. Choose a pattern suitable for the actual naming convention.

### 7.2. Multiple Organizations or Branches

Each provider ID can configure a separate discovery scope depending on module/version capabilities. If multiple organizations need to be scanned, declare separate provider entries and ensure appropriate host/credentials. If the main branch is `trunk` or `develop`, update `filters.branch` to the branch intended as the source of truth.

Do not configure the provider to scan all branches if many branches contain experimental descriptors or unapproved metadata.

### 7.3. Catalog Rules

The Catalog backend enforces an entity kind allowlist. Verify that the project's `catalog.rules` permits the kinds used in the lab, at minimum `Component` and related kinds such as `Group`/`System` if needed to resolve owners/systems.

Illustrative example:

~~~yaml
catalog:
  rules:
    - allow:
        - Component
        - API
        - Resource
        - System
        - Domain
        - Group
        - User
~~~

This is an illustrative configuration; merge it with the project's existing rules rather than overwriting and losing other valid kinds. Do not expand the allowlist arbitrarily.

## 8. Running Discovery and Verifying Initial Ingestion

After configuring the module, integration, and provider:

1. Verify the backend starts without config parsing errors.
2. Confirm the GitHub provider module is loaded.
3. Confirm credentials can read the organization.
4. Confirm the `orders-api` repository matches the filter and branch.
5. Confirm `catalog-info.yaml` is at the right path.
6. Wait for the first discovery cycle or configured schedule.
7. Open the Software Catalog in the Backstage UI.
8. Search for `orders-api` and open the entity detail page.

Expected entity reference:

**Component:default/orders-api**

### 8.1. Checking Displayed Fields

| Location | Expected Result |
|---|---|
| Entity title | Orders API |
| Description | API managing order lifecycles for the commerce platform. |
| Kind | Component |
| Type | service |
| Lifecycle | production |
| Owner | Group `platform-team` |
| System | `commerce` if the System entity exists |
| Tags | java, commerce, backend |
| Source | Location linking the repository and `catalog-info.yaml` |
| Repository annotation | Correct GitHub project slug |

If the owner has no link or the `ownedBy` relation is not created, check the Group entity and reference. A syntactically valid owner string may still fail to resolve if the Group has not been ingested yet.

### 8.2. Checking Relations

The Catalog processes entity references to create relations between the Component and its owner/System. Open the entity page and check:

- The Component is owned by the desired Group.
- The Component belongs to the desired System if declared.
- The repository link points to the correct repository.
- Entity source/location reflects the descriptor in the repository.

Do not check only the title. An entity may appear in the Catalog while its owner or system reference is broken.

## 9. Modifying Metadata and Verifying Synchronization

This is the core part of the hands-on exercise. Modify metadata in the source repository and verify that the existing entity is updated.

### 9.1. Updating the Descriptor

Edit `catalog-info.yaml` on the configured branch:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
  title: Orders API
  description: API handling orders, shipping status, and reconciliation for the commerce platform.
  tags:
    - java
    - commerce
    - backend
    - order-management
  annotations:
    github.com/project-slug: acme-platform/orders-api
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/commerce-team
  system: commerce
~~~

In this update:

- The description is clarified further.
- The `order-management` tag is added.
- The owner changes from `group:default/platform-team` to `group:default/commerce-team`.
- The entity identity `Component:default/orders-api` is preserved.

Before changing the owner, confirm that Group `commerce-team` already exists in the Catalog. If not, ingest the Group from a managed organizational source first.

Commit and push the change:

~~~bash
git add catalog-info.yaml
git commit -m "Update orders-api catalog ownership and metadata"
git push origin main
~~~

### 9.2. Waiting for the Provider and Catalog to Process the Change

For an already discovered repository, the Catalog stores the descriptor's location. When the source changes, the Catalog needs to refresh the location/entity to read the new content. The provider also continues running on its schedule to detect repository or location changes.

- Wait for the provider schedule if a new repository was just added or discovery conditions changed.
- For an existing entity/location, use the Refresh action on the Catalog page if supported by your deployment's UI/permissions.
- Watch backend logs to confirm successful fetch and processing.
- Wait for Catalog processing to finish, then reload the entity detail page.

Update timing depends on the schedule, cache, GitHub API speed, and Catalog processing queue. Do not assume a freshly pushed commit will appear instantaneously.

### 9.3. Evidence to Record

| Evidence | Before Update | After Update |
|---|---|---|
| Entity ref | Component:default/orders-api | Unchanged |
| Description | Initial description | New description |
| Tags | java, commerce, backend | Includes `order-management` |
| Owner | platform-team | commerce-team |
| Source repository | acme-platform/orders-api | Still correct repository |
| Processing status | Succeeded | Refresh/processing succeeded |
| Relations | ownedBy platform-team | ownedBy commerce-team |

Capture or record the entity detail before and after the update. Record the commit SHA, push timestamp, Catalog refresh timestamp, and displayed results for traceability.

### 9.4. Distinguishing Metadata Updates from Entity Identity Changes

If `metadata.name` is changed from `orders-api` to `orders-service`, the Catalog treats it as a new entity ref. The old entity may be removed when the source is reprocessed and the new entity is created. This is not a simple rename on the same identity; other references and links pointing to the old entity must be checked.

This lab only changes `description`, `tags`, and `owner` to demonstrate updating metadata without changing identity.

## 10. Checking via the Catalog API and Backend Logs

You can use the Catalog UI or your environment's API to verify. The API endpoint and authentication depend on the Backstage version and backend configuration.

Example calling the Catalog entities endpoint from a logged-in/authorized environment:

~~~bash
curl -H "Authorization: Bearer $BACKSTAGE_TOKEN" \
  "http://localhost:7007/api/catalog/entities/by-name/component/default/orders-api"
~~~

If the environment does not allow direct calls with a bearer token, use the deployed session/auth flow. Do not place real tokens in shell history or record tokens in lab reports.

Results to cross-check:

- `kind` is `Component`.
- `metadata.name` is still `orders-api`.
- `metadata.description` and `metadata.tags` have the new values.
- `spec.owner` is `group:default/commerce-team`.
- `relations` has the corresponding owner relation once the Group is resolved.
- `metadata.annotations` and source location still point to the correct repository.

If the endpoint for your version does not support the `by-name` route above, use the Catalog backend API reference in your installed Backstage version or check via the UI. Do not infer an endpoint from an example if the route does not exist.

### 10.1. Checking Backend Logs

Search logs for relevant keywords:

- GitHub provider ID.
- Organization and repository.
- Catalog location URL.
- Fetch/refresh operation.
- Entity validation or processing error.
- GitHub API rate limit or permission denied.

Do not enable debug logs containing credentials or sensitive request headers in production.

## 11. Troubleshooting Common Issues

| Symptom | Possible Cause | Checks and Resolution |
|---|---|---|
| Repository not seen | Provider not registered or filter does not match | Check backend module, provider ID, organization, branch, and regex |
| Repository exists but no entity | Wrong `catalogPath`, file not on selected branch, or invalid YAML | Open raw file on the right branch; check path/case and schema |
| Provider cannot connect to GitHub | Token lacks permission, wrong host, or expired | Check secret, GitHub integration, and minimal read permissions |
| Private repo not discovered | Credential lacks access to repository | Grant read access to target repo/org and check app installation |
| Entity reports processing error | Invalid YAML, invalid schema field, or blocked kind | View processing error and catalog rules |
| Owner does not resolve | Group/User not in Catalog yet or wrong namespace/name in ref | Ingest owner entity and verify entity ref |
| Stale metadata after commit | Schedule not reached, location not refreshed, or processing pending | Refresh entity/location if allowed; check schedule and logs |
| Two entities with duplicate names | Multiple sources declare the same entity ref | Check locations and standardize on one owning source |
| Entity disappears after change | Descriptor deleted, provider filter no longer matches, or repo lost access | Check source, branch, filter, and provider events |
| API rate limit | Scanning too many repositories or schedule too frequent | Narrow filter, adjust schedule, and review quota |
| TechDocs link not working | Annotation points to directory without config/docs | Check `mkdocs.yml` and TechDocs build; remove annotation if unused |

### 11.1. Distinguishing Discovery Errors from Processing Errors

If a repository does not appear as a location, investigate discovery/provider first: organization, filter, credentials, schedule, and GitHub API.

If the location exists but the entity is invalid or does not update, investigate Catalog processing: fetch URL, YAML/schema, entity references, catalog rules, and processor logs.

Separating these two layers avoids rotating credentials when the real issue is invalid YAML, or editing descriptors when the provider has never discovered the repository.

## 12. Security and Governance of Metadata Sources

Metadata in the Catalog affects how users find services, contact owners, and navigate tools. Therefore, data sources must be governed as part of platform engineering.

### 12.1. Credentials

- Store GitHub tokens/App credentials in a secret manager.
- Grant only necessary read permissions.
- Rotate credentials and assign a responsible owner.
- Do not put tokens into `catalog-info.yaml`, Git history, or TechDocs.
- Do not log `Authorization` headers or secret environment variables.

### 12.2. Controlling Repository Discovery

- Restrict organizations and repository filters to a managed scope.
- Scan only branches with a clear review process.
- Require pull request reviews for `catalog-info.yaml` changes.
- Assign valid owners and validate Group/User references.
- Monitor ownerless entities, duplicate entities, and stale sources.
- Establish a process to remove repositories from the Catalog when archived/deleted.

### 12.3. Permissions in Backstage

Authentication determines who the user is; authorization decides what they can view or perform. Do not assume every portal user is allowed to refresh, register, or edit every entity. Apply permission policies based on roles and organizational governance processes.

Repository descriptors are input data from SCM. Only accept repositories within a trusted scope with proper code review. Do not place credentials or sensitive content in widely visible metadata.

## 13. Extended Hands-on Exercises

After completing the `orders-api` Component, perform the following checks in the lab:

### Exercise A — Add a Second Repository

1. Create an `inventory-api` repository in the same organization.
2. Add `catalog-info.yaml` with a unique entity name.
3. Ensure the owner and system already exist.
4. Wait for the discovery schedule.
5. Confirm the new entity appears without registering the location manually.

**Expected result:** The provider automatically detects the second repository and the Catalog creates the corresponding Component.

### Exercise B — Test Filters

1. Create a repository without `catalog-info.yaml`.
2. Create a repository with a descriptor on a branch different from the configured branch.
3. Create a repository whose name does not match the regex filter.
4. Run/wait for discovery.
5. Compare which repositories are discovered and explain why.

**Expected result:** Only repositories meeting organization, branch, path, and filter criteria are processed by the discovery provider.

### Exercise C — Test an Invalid Owner Reference

1. In the lab, change the owner to a non-existent Group.
2. Commit and wait for Catalog processing.
3. Inspect the processing error or missing relation.
4. Create/ingest a valid Group from a managed source.
5. Refresh and confirm the `ownedBy` relation resolves.

**Expected result:** Learners distinguish descriptor syntax errors from unresolved reference errors.

### Exercise D — Test Entity Identity

1. Record the current entity ref.
2. Test changing `metadata.name` on a lab branch.
3. Observe the Catalog recognizing a new entity and handling the old source.
4. Restore the original `metadata.name`.
5. Document the impact on entity references.

**Expected result:** Understand that `metadata.name` is identity, not a display field to be changed arbitrarily.

## 14. Acceptance Checklist

- [ ] GitHub integration points to the right host and credentials come from secrets.
- [ ] The GitHub discovery module is registered in the Catalog backend.
- [ ] Provider ID, organization, branch, path, and schedule are configured.
- [ ] The repository matches the filter and has a valid `catalog-info.yaml`.
- [ ] The Component appears automatically in the Software Catalog.
- [ ] Entity ref, title, description, tags, and annotations are correct.
- [ ] Owner and System references resolve.
- [ ] Source location links to the correct repository.
- [ ] Metadata updates were committed on the correct branch.
- [ ] Catalog displays the new description/tags/owner after refresh/processing.
- [ ] Entity identity remained unchanged during the metadata update.
- [ ] Backend logs have no remaining related processing errors.
- [ ] Credentials were not committed or written to logs.
- [ ] Repository filters and permissions fit the organizational scope.

## 15. Self-Check Questions

1. How do GitHub integration and the GitHub discovery provider differ in responsibility?
2. What role does `catalog-info.yaml` play in the Software Catalog?
3. Why must you ensure a Group is ingested before using it as `spec.owner`?
4. How does a discovery provider differ from Catalog processing?
5. If a repository was just created but has not appeared in the Catalog yet, what conditions should you check?
6. When editing `description` and `tags`, why does the entity ref remain unchanged?
7. If `metadata.name` is changed, how may the Catalog handle the entity?
8. Why can an overly frequent discovery schedule cause rate limits?
9. In principle, what GitHub permissions are needed for the provider to read repositories?
10. How do you distinguish a repository discovery error from a descriptor processing error?
11. Why should tokens not be committed into app config?
12. What evidence proves a metadata update was successfully processed by the Catalog?

**Reference answers:** (1) Integration provides connectivity/credentials; the provider finds repositories and locations. (2) The descriptor declares the entity and metadata. (3) The Catalog needs the target entity to resolve references and create relations. (4) Discovery finds sources; processing reads, validates, and stores entities. (5) Check module, credentials, organization, filter, branch, path, and schedule. (6) `kind`/`namespace`/`name` form identity, while `description`/`tags` are updatable metadata. (7) It may create a new entity ref and remove the old entity when the source refreshes. (8) Continuous scanning of many repositories consumes GitHub API quota. (9) Read permissions on metadata/contents and read permissions on organization/repository listings within scope. (10) Missing location is discovery; existing location with an invalid entity is processing. (11) Tokens are secrets and risk exposure via Git/history/logs. (12) Commit SHA, successful refresh/processing, entity detail showing new values, and resolved owner relation.

---

**Operational principle:** Managed repositories are the source of truth for Component metadata; the provider is responsible for discovering repositories automatically, and the Catalog is responsible for validating and resolving entities. An update is only considered complete when the source, processing status, displayed metadata, and owner/system relations have all been verified.
