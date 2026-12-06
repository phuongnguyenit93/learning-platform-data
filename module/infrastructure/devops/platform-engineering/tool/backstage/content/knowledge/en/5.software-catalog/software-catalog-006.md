# Registering Your First Entity from a Repository

> **Chapter: Software Catalog.** In **DEVOPS_BACKSTAGE**, the Software Catalog helps developers discover services, APIs, resources, and responsible teams. A common starting point is storing a `catalog-info.yaml` descriptor alongside source code in a Git repository, then registering the descriptor so Backstage reads and creates the entity. This lesson walks through the full workflow from preparing a repository, declaring metadata, and registering a location to verifying the entity and troubleshooting errors.

## 1. Objectives and Expected Outcome

After this hands-on lesson, you will be able to:

1. Prepare a repository with a structure suitable for Backstage to read entity descriptors.
2. Write a minimal `catalog-info.yaml` for a `Component` and understand the required fields.
3. Distinguish between repository, descriptor, location, and entity.
4. Register a descriptor from the Backstage UI or via Catalog configuration.
5. Verify that the entity has been ingested, its owner resolved, and its source location is accurate.
6. Diagnose URL errors, Git credentials, YAML/schema errors, Catalog policies, and asynchronous processing issues.
7. Apply security and governance rules so only trusted repository sources can join the Catalog.

The final result is an entity with an identifier like:

```text
component:default/hello-platform
```

This entity appears in the Software Catalog with its name, description, type, lifecycle, owner, and link to the source repository.

## 2. Understanding the Objects in the Workflow

Before taking action, distinguish four concepts:

| Concept | Example | Role |
|---|---|---|
| **Repository** | `https://github.com/acme/hello-platform` | Stores source code, configuration, and documentation |
| **Entity descriptor** | `catalog-info.yaml` | YAML file describing one or more entities |
| **Location** | URL to `catalog-info.yaml` in Git | Source the Catalog is instructed to read |
| **Entity** | `component:default/hello-platform` | Record processed, stored, and served via API by the Catalog |

Registering a repository does not mean Backstage automatically scans every YAML file inside it. Typically you register the **path to a descriptor** or configure a provider responsible for discovering entities under specific rules.

Basic flow:

```mermaid
flowchart TD
  A["Git repository"] --> B["catalog-info.yaml"]
  B --> C["Register Existing Component<br/>or catalog.locations"]
  C --> D["Catalog Location"]
  D --> E["Read file from Git"]
  E --> F["Parse YAML + validate"]
  F --> G["Catalog processors"]
  G --> H["Store entity + relations"]
  H --> I["Catalog API"]
  I --> J["Software Catalog UI"]
  F -->|"Error"| X["Processing error"]
```

**Important point:** the UI may report that the location was accepted before entity processing finishes. Wait for Catalog processing to complete and check the entity page/processing status to confirm the result.

## 3. Prerequisites Before Registration

### 3.1 Backstage and Catalog Are Running

You need a Backstage portal where:

- The frontend has a **Catalog** page and entity registration feature if using the UI.
- The backend has the Catalog plugin installed and registered.
- The Catalog backend can reach the repository URL from its runtime environment.
- The operator has permission to register locations according to organizational policy.
- If the repository is private, the backend has appropriate Git integration/credentials to read the file.

If the portal does not show **Register Existing Component**, the team may have hidden this feature or replaced it with a pull-request/provider-based registration workflow. Use the workflow supported by your portal.

### 3.2 Repository Is Readable by Backstage

Example using GitHub:

```text
https://github.com/acme/hello-platform
```

The Backstage backend must be able to reach the Git host from the deployment environment's network. A public repository can usually be read without dedicated credentials; a private repository requires an integration and corresponding read permissions.

For GitHub, integration configuration is placed on the backend in the application config. General pattern:

```yaml
integrations:
  github:
    - host: github.com
      # Credentials provided by the backend environment.
      # Do not commit tokens/private keys to the repository.
      apps:
        - appId: ${GITHUB_APP_ID}
          clientId: ${GITHUB_CLIENT_ID}
          clientSecret: ${GITHUB_CLIENT_SECRET}
          webhookSecret: ${GITHUB_WEBHOOK_SECRET}
          privateKey: ${GITHUB_PRIVATE_KEY}
```

This is an illustrative structure for a GitHub App integration; exact required fields depend on the version and authentication method in use. Secrets must be supplied via a secret manager or secure backend environment injection. Only grant the repository read permissions needed by the Catalog.

If using GitLab, Bitbucket, or an internal Git host, integration configuration and URL readers differ. Do not copy a GitHub configuration verbatim to another provider.

### 3.3 Identify the Owner Before Creating the Descriptor

A Component typically has `spec.owner`. Choose a Group/User already in the Catalog, for example:

```text
group:default/platform-team
```

If the Group entity has not been ingested yet, use an existing owner or follow your policy's Group registration workflow. Merely writing an owner string in YAML does not create a Group and does not grant permissions to team members.

## 4. Creating a Sample Repository

In a sandbox repository `hello-platform`, place the descriptor at the repository root:

```text
hello-platform/
├── catalog-info.yaml
├── README.md
├── src/
│   └── ...
└── docs/
    └── ...
```

The common default filename is `catalog-info.yaml`, though the Catalog will not automatically find this file in every repository unless a location/provider is configured. You can place the descriptor in a subdirectory as long as you register the exact URL and portal rules permit it.

To focus on Catalog registration, this lesson only requires the descriptor file and a README. Actual source code is not required for the Catalog to create an entity.

### 4.1 Writing Your First Descriptor

Create `catalog-info.yaml`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: hello-platform
  title: Hello Platform
  description: Sample service used to register into the Backstage Software Catalog
  tags:
    - demo
    - platform
  annotations:
    github.com/project-slug: acme/hello-platform
spec:
  type: service
  lifecycle: experimental
  owner: group:default/platform-team
```

Replace `acme/hello-platform` with your actual organization and repository. If the portal does not use the GitHub integration, remove the `github.com/project-slug` annotation or replace it with one matching your installed provider.

Explanation:

- `apiVersion` selects the Catalog entity descriptor format.
- `kind: Component` indicates this is a software component.
- `metadata.name` produces the identifier `component:default/hello-platform` when the default namespace is `default`.
- `title` and `description` help users understand the entity in the UI.
- `tags` support classification and search.
- `annotations` provide metadata for integration plugins; annotations do not activate a plugin if that plugin is not configured.
- `spec.type` and `spec.lifecycle` classify the service and its lifecycle stage.
- `spec.owner` links the service to the responsible team.

### 4.2 Choosing Namespace and Owner

If an explicit namespace is needed:

```yaml
metadata:
  name: hello-platform
  namespace: platform
```

Then the entity ref is:

```text
component:platform/hello-platform
```

Namespace affects identity and references. If you change the namespace, update links elsewhere. Do not confuse an entity namespace with a Kubernetes namespace.

If the owner is another Group, use a full entity reference:

```yaml
spec:
  owner: group:default/platform-team
```

The owner must exist in the Catalog for the relation to resolve. If teams are synced from an IdP, prefer using Groups managed by the official identity source.

### 4.3 Pre-Commit Checks

Before pushing, review:

- YAML indentation is consistent; `metadata.name` is nested inside `metadata`.
- `apiVersion`, `kind`, and `metadata.name` are all present.
- `kind` and `spec` match the schema.
- `tags` is a list of strings; `annotations` is a string key/value map.
- Owner reference has the right kind, namespace, and name.
- No tokens, passwords, private keys, or confidential details are in the descriptor.
- Repository annotation matches the real repository.
- The file is on a branch and path readable by Backstage.

You can validate YAML syntax using project lint/IDE tools. However, successful YAML parsing does not prove the entity complies with the Catalog schema or policies.

## 5. Pushing the Descriptor to Git

Save and commit the file on an appropriate branch:

```bash
git add catalog-info.yaml
git commit -m "Add Backstage catalog descriptor"
git push origin <branch>
```

After pushing, determine the URL pointing directly to the descriptor file in the repository. GitHub example:

```text
https://github.com/acme/hello-platform/blob/main/catalog-info.yaml
```

If the descriptor is in a subdirectory:

```text
https://github.com/acme/hello-platform/blob/main/service/catalog-info.yaml
```

Use a branch pushed to the remote and readable. The root repository page URL cannot replace the descriptor file URL when a registration form requires a specific catalog file.

For other Git providers, the path format may differ. Use the file URL supported by your environment's Backstage URL reader/integration; do not switch to a raw URL unless required by your provider's guidelines.

## 6. Method A — Registering from the Backstage UI

This method is suitable when the portal lets developers register entities manually.

### 6.1 Open the Registration Feature

1. Sign in to the Backstage portal.
2. Open **Catalog**.
3. Select **Register Existing Component** or an equivalently named registration button.
4. Paste the URL pointing to the committed `catalog-info.yaml`, e.g., `https://github.com/acme/hello-platform/blob/main/catalog-info.yaml`.
5. Proceed so Backstage reads the file and shows a preview/validation step if supported by the UI.

Button labels, routes, and confirmation steps depend on frontend/plugin versions and portal customizations. If this feature is unavailable, switch to location configuration or your internal workflow.

### 6.2 Inspect the Preview

Before confirming, verify the detected data:

| Field | Expected Value |
|---|---|
| Kind | `Component` |
| Namespace | `default` |
| Name | `hello-platform` |
| Title | `Hello Platform` |
| Type | `service` |
| Lifecycle | `experimental` |
| Owner | `group:default/platform-team` |

If the UI reports it cannot read the file, check the URL, branch, path, and backend read permissions. If it reads the YAML but reports a descriptor error, check structure and schema. If the owner is missing, verify the Group has been ingested.

### 6.3 Confirm Registration

Once the data is valid and you have permission:

1. Click **Register** or the equivalent confirmation action.
2. Note any confirmation message and entity/location URL provided.
3. Return to the Catalog and search for `hello-platform`.
4. Open the entity page and wait for processing to finish.
5. Check owner, tags, annotations, and the source location link.

A message that the location was added only confirms source registration. If the entity does not appear yet, check processing status and backend logs rather than submitting repeatedly.

## 7. Method B — Registering via catalog.locations in Configuration

In development environments or for centrally governed platform entities, locations can be declared in backend configuration.

Example:

```yaml
catalog:
  locations:
    - type: url
      target: https://github.com/acme/hello-platform/blob/main/catalog-info.yaml
      rules:
        - allow: [Component]
```

Some environments use custom URL readers/integrations or require different URL formats for Git hosts. Use the format supported by your deployed Backstage version and integration.

Notes:

- This example **adds** to existing `catalog.locations`; do not overwrite the project's existing location list.
- `type: url` indicates the Catalog reads the descriptor over a URL.
- `target` must point to the exact YAML file.
- `rules` restrict which kinds are accepted from the location.
- Configuration is loaded by the backend on startup; a restart or rollout may be required depending on deployment.

This approach works well for seed data, platform entities, and demo environments. With hundreds of repositories, maintaining URLs manually in config scales poorly; consider an entity provider or automated registration following governance workflows.

### 7.1 Comparing the Two Registration Methods

| Criterion | UI Register | `catalog.locations` Config |
|---|---|---|
| Who operates it | Users with portal permissions | Admins/ops managing backend configuration |
| Changing sources | Registered via UI | Editing config files and deploying |
| Best suited for | Onboarding individual entities, experimentation | Seed entities, centrally managed locations |
| Tracking changes | Via UI, locations, and environment audit/logs | Via Git/config deployment |
| Scaling to many repos | Requires appropriate workflow and permissions | Becomes verbose if listed manually |

Another option is an **Entity Provider**: an integration plugin that pulls entity lists from a source system, syncs on a schedule or events, and manages the set of entities it owns. This is ideal for automated repository discovery at organizational scale. Having an entity provider does not imply the Catalog automatically scans every repository on a Git host.

## 8. Verifying the Registered Entity

After registration, open the Catalog and search for `hello-platform`. Expected entity ref:

```text
component:default/hello-platform
```

Verify each part:

1. **Kind:** Component.
2. **Name/title:** `hello-platform` / `Hello Platform`.
3. **Description:** sample service description.
4. **Type/lifecycle:** `service` / `experimental`.
5. **Owner:** `platform-team` with a link to the Group.
6. **Tags:** `demo`, `platform`.
7. **Source location:** link to the repository/descriptor file on the right branch.
8. **Annotations:** GitHub metadata if the plugin/integration is active.

If the entity appears but the owner cannot be opened, the Group may not be registered yet or the reference does not match. If the entity page has a broken repository link, check the annotation and descriptor URL.

### 8.1 Checking via the Catalog API

The Catalog API can be used to confirm the entity has been processed. A common endpoint:

```http
GET /api/catalog/entities/by-name/component/default/hello-platform
```

The full URL depends on the portal's backend base URL and reverse proxy. Use an appropriate API client/authentication mechanism; avoid sharing access tokens or cookies when posting verification outputs.

The processed entity response may include fields like `metadata`, `spec`, `relations`, and source metadata. Do not assume the response matches the raw YAML verbatim, as processors can add relations and system fields.

### 8.2 Checking Source Location and Processing Status

The Catalog can display source info or processing status on the entity page/API. Verify:

- The entity was created from the expected registered location.
- The source URL points to the desired branch/file.
- There are no parse, validation, or processor errors.
- Key entity references have been resolved.

A descriptor may be read successfully yet still emit warnings because a relation cannot find its target entity. Resolve warnings by ingesting the target entity or correcting the reference.

## 9. Updating the Descriptor After Registration

One benefit of co-locating descriptors in repositories is that metadata can be reviewed and updated via pull requests.

Example description update:

```diff
-  description: Sample service used to register into the Backstage Software Catalog
+  description: Sample service managing the payment lifecycle in the staging environment
```

Workflow:

1. Create a branch and edit `catalog-info.yaml`.
2. Open a pull request following the repository's review workflow.
3. Merge into the branch tracked by the Catalog location.
4. Wait for Catalog refresh/processing per configuration.
5. Open the entity and confirm the updated description.

Not every change appears instantaneously. Refresh frequency, webhook mechanisms, providers, or catalog processing depend on configuration. If the source changed but the entity has not updated, inspect location refresh and Catalog logs.

### 9.1 Rename Entities with Caution

`metadata.name` is part of the entity identity. Renaming `hello-platform` to `platform-hello` may cause the Catalog to treat it as a new entity and break existing references pointing to the old entity.

Before renaming:

- Find Components/APIs/Resources referencing the entity.
- Update related owners, systems, dependencies, or links as needed.
- Check dashboards, plugins, or automation storing the entity ref.
- Plan how to handle the old entity and migrate links.

Simply edit `metadata.title` if the goal is merely changing the display name.

## 10. Common Errors and Troubleshooting

| Symptom | Possible Cause | How to Check/Fix |
|---|---|---|
| Register button missing | Portal hides the feature or lacks the frontend route | Ask about the portal's registration process; use supported method |
| Cannot load URL | Wrong host/path/branch or backend lacks network access | Test URL from an appropriate environment; check DNS/TLS/egress |
| 404 reading descriptor | File not pushed, wrong filename, or wrong path | Check file URL on remote and branch |
| 401/403 from Git host | Private repo or integration lacks permissions | Check Git App/token on backend; grant minimum read scope |
| UI reads YAML but Register rejected | Missing registration permission or blocked by Catalog policy | Check permissions/policies and allow rules |
| YAML parse error | Wrong indentation, quotes, or data types | Fix syntax and re-validate the file |
| Invalid entity descriptor | Missing root fields or spec invalid for kind/schema | Cross-check the kind's descriptor format |
| Owner has no link | Group/User not in Catalog or wrong ref | Ingest owner entity and verify namespace/name |
| Entity already exists | Another location registered the same entity | Identify authoritative source; avoid duplicate registrations |
| Location added but entity not visible | Catalog processing unfinished or errored | Check processing status and backend logs |
| Entity not updated after merge | Refresh hasn't run or location tracks another branch | Check target branch, refresh interval, and webhook/provider |
| Wrong repository link | Erroneous annotation or source URL | Cross-check org/repo slug and descriptor URL |
| Entity appears but Docs fail | TechDocs unconfigured or unpublished | Check annotation, mkdocs, generator, and publisher |

### 10.1 Systematic Debugging Order

1. **Check the URL:** does the file exist on the remote, on the right branch, at the right path?
2. **Check permissions:** can the Backstage backend read the repository? Are credentials valid for the host and scope?
3. **Check the descriptor:** does the YAML parse and contain all required fields?
4. **Check policy:** is the kind allowed from this location? Does the user have registration permission?
5. **Check processing:** was the location accepted? Does the entity have processor/schema errors?
6. **Check references:** do owner and dependencies point to existing entities?
7. **Check refresh:** has the Catalog read the latest descriptor version?

Use Browser DevTools to inspect frontend requests and backend logs to trace the Catalog. When sharing errors, provide only credential-free URLs, entity refs, status codes, and redacted log snippets.

## 11. Security and Governance of Registration Sources

Registering repositories creates a pipeline reading data from Git into the backend. This is a trust boundary that must be governed.

- **Source allowlist:** restrict allowed Git hosts, organizations, projects, or domains by policy.
- **URL restrictions:** prevent users from causing the backend to reach internal addresses or untrusted endpoints. Apply appropriate policies/URL readers to mitigate SSRF risks.
- **Least-privilege credentials:** Git integrations only need read access to repositories required by the Catalog; never grant admin permissions unnecessarily.
- **Server-side secrets:** tokens/private keys must never be stored in `catalog-info.yaml`, annotations, frontend config, or task outputs.
- **Change reviews:** descriptors affect ownership and software discovery; review changes like code, especially for owner, system, lifecycle, and annotations.
- **Manage authoritative sources:** clarify which repository/provider owns an entity to avoid multiple locations writing the same identity.
- **Track and revoke:** have a process to remove locations/entities when repositories are archived, transferred, or decommissioned.
- **Do not equate metadata with permissions:** owner in the Catalog helps locate maintainers, whereas backend permission policies decide whether a user can execute sensitive actions.

In enterprise environments, avoid opening unrestricted URL registration to everyone unless the backend has policies protecting sources. A pull request to a central catalog repository or a controlled discovery provider may be more appropriate.

## 12. Hands-On Exercise

### Task

Register a service named `hello-platform` from a sandbox repository into the Catalog.

### Steps

1. Create a sandbox repository and add `catalog-info.yaml` following the template in Section 4.
2. Select an existing Group owner in the Catalog; if none exists, register a Group via an authorized workflow.
3. Commit and push the descriptor to a branch readable by Backstage.
4. Use **Register Existing Component** to register the file URL; if the portal does not support it, declare the location via governed configuration.
5. Wait for processing and search for `component:default/hello-platform`.
6. Inspect metadata, owner, tags, annotations, and source location.
7. Update the description via a pull request, merge it, and verify the Catalog updates.
8. Introduce a controlled error in the sandbox (such as a wrong owner reference), observe the processing warning/error, and then fix it.

### Completion Criteria

- The entity appears in the Catalog with the right identifier.
- Metadata matches the descriptor.
- Owner resolves to a valid Group/User.
- Source location points to the right repository and file.
- You can explain the registration method used and the backend processing flow.
- You know where to inspect when URLs, credentials, schemas, or policies fail.
- No secrets exist in the repository descriptor or shared logs.

### Self-Check Questions

1. What is the difference between repository URL, descriptor URL, location, and entity ref?
2. Why does registering the root repository URL not necessarily register the Component?
3. When should you use UI Register versus `catalog.locations` config or an Entity Provider?
4. If the Catalog accepted a location but no entity appears yet, which status should you inspect?
5. Why do private repositories need credentials on the backend?
6. How does changing `metadata.name` differ from changing `metadata.title`?
7. Why should arbitrary URL registration not be open to everyone in the Catalog?

## 13. References

- [Software Catalog — Registering Components](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Software Catalog — Locations](https://backstage.io/docs/features/software-catalog/configuration/)
- [Software Catalog — Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Software Catalog — External Integrations](https://backstage.io/docs/integrations/)
- [Backstage — Catalog Model](https://backstage.io/docs/features/software-catalog/catalog-model/)

> **Version note:** registration button labels, URL readers, Git integrations, catalog rules, and location management may vary across Backstage versions or customized portals. Check the documentation and policies of the instance you are using. This exercise focuses on registering a descriptor from a repository; a dedicated Content QA review has not yet been performed.
