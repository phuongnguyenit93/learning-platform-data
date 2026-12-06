# Trying Sample Catalog, Templates, and TechDocs

> **Chapter: Getting Started** — Hands-on lab for `DEVOPS_BACKSTAGE`, the module for building a developer portal with Backstage combining Software Catalog, ownership metadata, Software Templates, TechDocs, plugin development, DevOps integrations, and identity management. The goal is to experience these three foundational capabilities before expanding into a self-service portal in a secure environment.

## 1. Objectives and Outcomes

After this lesson, you will be able to:

1. Locate a Component in the **Software Catalog** and explain the meaning of name, kind, type, lifecycle, tags, and owner.
2. Register sample entities, resolve ownership relationships to a Group, and recognize errors when a catalog source has not been processed.
3. Run a simple **Software Template** via the Create page; inspect the form, task, individual steps, and task logs.
4. View **TechDocs** attached to a Component; understand the roles of the `backstage.io/techdocs-ref` annotation, `mkdocs.yml`, and the `docs/` folder.
5. Distinguish between ingesting metadata into Catalog, executing Scaffolder tasks, and building/publishing TechDocs documentation.
6. Diagnose entity registration, template, authentication, generator, and publisher errors without exposing sensitive information.

There are two ways to try these features: the **fast path** using sample data already present in the portal, and the **hands-on path** creating example files directly inside the Backstage project used for learning. URLs and paths below are illustrative; verify against your actual version and deployment.

## 2. Recognizing the Three Capabilities

| Capability | Primary Inputs | Action in the Portal | Expected Output |
|---|---|---|---|
| Software Catalog | Entity YAML, catalog locations, or entity providers | Open Catalog, search Component, inspect owner | Entity page, metadata, relations |
| Software Templates | Entity `kind: Template`, form schema, Scaffolder actions | Open Create, fill out form, run template | Task ID, step logs, task status |
| TechDocs | Entity annotation, `mkdocs.yml`, `docs/*.md`, builder/publisher | Open Docs or entity Docs tab | Documentation pages and table of contents |

```mermaid
flowchart TD
    U["Developer"] --> FE["Backstage frontend"]
    FE --> C["Catalog"]
    FE --> S["Create / Scaffolder"]
    FE --> D["TechDocs"]
    Y["Component, Group YAML"] --> C
    T["Template YAML"] --> C
    C -->|"Template entity"| S
    C -->|"Component with annotation"| D
    S --> TASK["Scaffolder task<br/>steps + logs"]
    MD["mkdocs.yml + docs/"] --> BUILD["Generator / Publisher"]
    BUILD --> D
```

Common misconceptions to avoid:

- Registering `kind: Component` describes software to the Catalog; it **does not create a repository or deploy a service**.
- Registering `kind: Template` makes the template appear in Create; only when a user executes it does Scaffolder create a task.
- Adding `backstage.io/techdocs-ref` identifies where docs live; the Docs page still needs to be built and published per configuration.
- `spec.owner` is responsibility metadata. It does not replace authorization rules governing who may create repositories or trigger deployments.

## 3. Preparing the Environment

### 3.1 Starting from a Running Portal

Use a Backstage application in a development or sandbox environment where you have permission to operate. Open the frontend URL and sign in using your environment's auth mechanism. If Backstage is already provisioned, skip project creation.

Common initialization commands when a new project is needed:

```bash
npx @backstage/create-app@latest
# Choose an application name when prompted.
cd <app-name>
yarn dev
```

You need Node.js, Yarn, and dependencies matching your Backstage version. A Backstage dev setup typically serves the frontend at `http://localhost:3000` and backend at `http://localhost:7007`, though you should confirm actual addresses in config and startup logs. TechDocs may require Docker or MkDocs installed on the backend host.

Verify the UI displays **Catalog**, **Create**, and **Docs** navigation items, or equivalent customized routes. If a section is missing, inspect the corresponding frontend/backend plugins rather than immediately assuming YAML files are invalid.

### 3.2 Understanding Entity References

Entities are typically referenced in the form:

```text
<kind>:<namespace>/<name>
```

Examples in this lesson:

```text
component:default/demo-payment
group:default/platform-team
template:default/lab-hello-service
```

`default` is the standard namespace when none is explicitly specified. Kind and namespace are part of an entity's identity. `metadata.name` should remain stable and unique within the same kind/namespace.

### 3.3 Observing Existing Data First

If the portal already contains demo data:

1. Open **Catalog**, filter by **Component**, and pick a service. Note Name, Type, Lifecycle, Owner, and Tags.
2. Click the owner and verify whether the corresponding Group/User entity exists.
3. Open **Create** and select a template intended for testing; inspect form fields before executing. Do not run templates capable of provisioning real infrastructure unless you know their impact scope.
4. When running a demo template, watch the task ID, step list, logs, and success/failure status. Task submission succeeding does not mean all steps have finished executing.
5. Open **Docs** and choose a sample document. If the Component you inspected has a Docs tab, open it and compare its rendered content with the source docs.

If any of the three capabilities lacks data, build the sample set in the next sections.

## 4. Creating a Reproducible Sample Dataset

In your learning Backstage monorepo, create `examples/backstage-lab/` at the application root:

```text
backstage-app/
├── app-config.yaml
├── packages/
│   ├── app/
│   └── backend/
└── examples/
    └── backstage-lab/
        ├── group.yaml
        ├── catalog-info.yaml
        ├── mkdocs.yml
        ├── docs/
        │   ├── index.md
        │   └── runbook.md
        └── template/
            └── template.yaml
```

All filenames used throughout this lesson form one cohesive set. The Component and Group entities share ownership; the Component links to TechDocs; the simple Template only logs parameters, sufficient to observe the Scaffolder workflow without needing GitHub or CI tokens.

### 4.1 Owning Group: `group.yaml`

```yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: platform-team
  description: Platform team responsible for the lab portal
spec:
  type: team
  profile:
    displayName: Platform Team
  children: []
```

This entity has the reference `group:default/platform-team`. `spec.type` describes the group type; `children: []` indicates no child groups are declared. It does not automatically sync membership from an identity provider. On a real portal, if the Group is already synced from an IdP, use the existing entity and avoid duplicate identities.

### 4.2 Service in Catalog: `catalog-info.yaml`

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: demo-payment
  title: Demo Payment Service
  description: Simulated service for Backstage lab exercises
  tags:
    - demo
    - backstage
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: experimental
  owner: group:default/platform-team
```

Field breakdown:

| Field | Content | Verify in UI |
|---|---|---|
| `kind: Component` | Entity describing a software component | Component filter |
| `metadata.name` | Technical identifier `demo-payment` | Entity URL and metadata |
| `metadata.title` | Human-readable title | Demo Payment Service |
| `metadata.tags` | Labels for search/filtering | `demo`, `backstage` |
| `spec.type` | Component type | `service` |
| `spec.lifecycle` | Lifecycle stage | `experimental` |
| `spec.owner` | Responsible team | `group:default/platform-team` |
| `backstage.io/techdocs-ref` | Documentation source directory | Docs tab/link when TechDocs is ready |

The `dir:.` annotation points to the directory holding documentation source files, resolved relative to the entity descriptor's location. That is why `mkdocs.yml` and `docs/` sit alongside `catalog-info.yaml` in this lesson. When registering sources differently, verify that the TechDocs processor can actually read that location.

**Test reading owner:** A Component page can display the text `platform-team` even when the Group has not been ingested yet. Click the owner link to check whether the corresponding Group page exists; if not, register `group.yaml` or fix the reference.

### 4.3 Scaffolder Template: `template/template.yaml`

```yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: lab-hello-service
  title: Lab - Test Service Parameters
  description: Logging demo template, creates no external resources
  tags:
    - demo
spec:
  owner: group:default/platform-team
  type: service
  parameters:
    - title: Service Information
      required:
        - name
      properties:
        name:
          title: Service Name
          type: string
          description: Use lowercase letters, numbers, and hyphens
          pattern: '^[a-z0-9][a-z0-9-]*$'
        description:
          title: Description
          type: string
          default: Backstage lab service
  steps:
    - id: summary
      name: Log entered parameters
      action: debug:log
      input:
        message: 'Received request to create service ${{ parameters.name }}'
```

How to read the template:

- `kind: Template` makes the YAML an entity in the Catalog and an option on Create.
- `parameters` defines the form; `required` and `pattern` constrain invalid inputs.
- `${{ parameters.name }}` substitutes the entered value when the action executes.
- `steps` is the task sequence. `debug:log` writes messages to task logs without creating repositories, CI jobs, or new entities.
- Actions must exist on the Scaffolder backend. On customized backends, inspect the registered action list if you hit `Unknown action ID`.

This example requires no Git provider configuration because it does not invoke `publish:github` or external write actions. Later, you can replace the demo action with `fetch:template`, Git publishing, and `catalog:register` according to environment permissions.

### 4.4 TechDocs Source: `mkdocs.yml` and Markdown

File `examples/backstage-lab/mkdocs.yml`:

```yaml
site_name: Demo Payment Service
nav:
  - Overview: index.md
  - Runbook: runbook.md
plugins:
  - techdocs-core
```

File `examples/backstage-lab/docs/index.md`:

```markdown
# Demo Payment Service

This is sample documentation for the DEVOPS_BACKSTAGE module.

## Objectives

- Locate the service in Software Catalog.
- Confirm owner is Platform Team.
- Access the runbook from the entity page.

[Read runbook](runbook.md)
```

File `examples/backstage-lab/docs/runbook.md`:

```markdown
# Runbook

## Quick Check

1. Open Catalog and locate Demo Payment Service.
2. Confirm owner is platform-team.
3. Open the Docs tab and read this document.

## When Documentation Fails to Open

- Check the backstage.io/techdocs-ref annotation.
- Check mkdocs.yml and the docs/ folder.
- Check generator and publisher logs.
```

`mkdocs.yml` defines the site name, navigation structure, and the TechDocs build plugin. Markdown files under `docs/` are source content; they must be processed by a generator and served by a publisher so the frontend can display them.

## 5. Registering Group, Component, and Template in Catalog

### 5.1 Direct Method: Declaring Catalog Locations

In the configuration loaded by the **Backstage backend**—typically `app-config.yaml` or your active dev config file—append these entries to the existing `catalog.locations` list:

```yaml
catalog:
  locations:
    - type: file
      target: ../../examples/backstage-lab/group.yaml
      rules:
        - allow: [Group]
    - type: file
      target: ../../examples/backstage-lab/catalog-info.yaml
      rules:
        - allow: [Component]
    - type: file
      target: ../../examples/backstage-lab/template/template.yaml
      rules:
        - allow: [Template]
```

This example targets a common monorepo where the backend runs from `packages/backend`, so verify how the backend resolves `../../examples/...` paths. If the backend runs inside a container/pod lacking those files, `type: file` will not work even though the files exist on your laptop.

**How to apply:** merge the new locations into the existing `catalog.locations` array; do not duplicate the `catalog`/`locations` keys or delete existing project locations. The backend may require a restart to pick up the new configuration. Afterward, Catalog processes entities asynchronously, so the UI may update after a brief moment.

`rules` restricts which entity kinds are accepted from each location. The Group is loaded explicitly so `owner` links on the Component and Template resolve cleanly. Do not register duplicate locations if the same entities already come from another provider.

### 5.2 Git URL Method: Registering from the UI

If the environment has Git integration and allows UI registration, you can commit these files to a sandbox repo and use **Catalog → Register Existing Component** (or equivalent) to register the source YAML URLs.

1. Ensure the backend has read access to the repository and can fetch raw contents of `catalog-info.yaml`.
2. Register the YAML URL and review the preview/validation screen before confirming.
3. Register `group.yaml` and `template/template.yaml` through the appropriate administrative workflow if policies allow.
4. Confirm entities appear in Catalog and the template appears in Create.
5. Keep `mkdocs.yml` and `docs/` in the same source tree referenced by the annotation so TechDocs can read them.

Some portals restrict registration permissions or only accept entities from approved providers or pull requests. In that case, follow the established registration workflow; do not grant extra permissions solely for experimentation.

### 5.3 Checking the Catalog

Open Catalog, filter by **Component**, and search for `demo-payment`. An application may use a route similar to:

```text
/catalog/default/component/demo-payment
```

Expected result: `Demo Payment Service`, Type `service`, Lifecycle `experimental`, two tags, and Owner `platform-team`. Click the owner to confirm the Group entity genuinely exists. Check the `backstage.io/techdocs-ref` annotation via metadata or the Catalog API when needed.

Reference Catalog API route:

```http
GET /api/catalog/entities/by-name/component/default/demo-payment
```

The actual endpoint may reside on a separate backend host and require valid credentials. Never hardcode dev hostnames into production applications.

## 6. Running the Sample Software Template

1. Open **Create** and locate `Lab - Test Service Parameters` or `lab-hello-service`.
2. Confirm the form displays `Service Name` and `Description`; name is required.
3. Enter `Demo Payment` to observe pattern validation; then correct it to `demo-reporting`.
4. Click **Create** or **Run** per the UI. Record the Task ID once Scaffolder accepts the request.
5. Open the logs and find the `summary` step. Expected output is a line equivalent to `Received request to create service demo-reporting`.
6. Verify the task's final status is succeeded. If it fails, inspect the failing step's error rather than looking only at a generic banner.

```mermaid
sequenceDiagram
    autonumber
    actor Dev as Developer
    participant UI as Create UI
    participant S as Scaffolder backend
    participant W as Task worker
    Dev->>UI: Enter name=demo-reporting
    UI->>S: Submit Template + parameters
    S-->>UI: taskId
    S->>W: Execute task
    W->>W: debug:log
    W-->>S: Logs + result
    UI->>S: Poll status
    S-->>UI: succeeded / failed
    UI-->>Dev: Task page + logs
```

**Key takeaway:** Seeing the template in Create proves the Template entity was ingested by Catalog. The task succeeding proves Scaffolder can accept requests and run actions. This sample **does not create any repository or new Component**, because `debug:log` only writes logs.

A real self-service template might add an action chain like:

```text
fetch:template (scaffold skeleton with catalog-info.yaml + docs/)
    -> publish:github or corresponding Git provider action
    -> catalog:register
    -> output links to repository / entity
```

Publishing steps depend on Git integrations, permissions, and server-side secrets. Never place tokens inside template YAML or publicly visible form parameters.

## 7. Opening TechDocs Attached to the Component

### 7.1 Confirming the Backend Can Build and Publish Documentation

TechDocs frontend and backend must be installed/registered, and the system needs an appropriate generator/publisher. A common dev configuration, **to be used only if the environment supports Docker**, is:

```yaml
techdocs:
  builder: local
  generator:
    runIn: docker
  publisher:
    type: local
```

- `builder: local`: lets the backend build documentation in a lab environment.
- `generator.runIn: docker`: requires Docker to be runnable from where the backend executes.
- `publisher.type: local`: uses local storage, suitable for single-instance dev; multi-replica production typically requires object storage and CI builds.
- If choosing `runIn: local` instead of Docker, the backend host needs compatible MkDocs/`mkdocs-techdocs-core` packages installed.

Merge settings into the existing `techdocs` block, preserving your team's build/publish model if using CI and shared storage. A YAML snippet alone does not install frontend/backend plugins.

### 7.2 Reading the Sample Page and Runbook

1. Open Catalog → `Demo Payment Service`.
2. Select the **Docs** tab if the app includes that content route, or open the **Docs** list and find this entity.
3. The landing page should show the heading `Demo Payment Service`, body text, and the `Read runbook` link.
4. Open **Runbook** and review the steps for the service.
5. If Docs is missing, check the annotation and frontend TechDocs plugin; if it appears yet content fails, inspect the source files, generator, and publisher.

A typical TechDocs frontend route:

```text
/docs/default/component/demo-payment
```

This route is illustrative; portals may customize it. Having a Component visible in Catalog **does not guarantee** its documentation has been built and published.

### 7.3 Source and Output Are Two Separate Layers

```mermaid
flowchart LR
  A["catalog-info.yaml<br/>techdocs-ref: dir:."] --> B["mkdocs.yml<br/>docs/*.md"]
  B --> C["MkDocs / TechDocs generator"]
  C --> D["Publisher / Storage"]
  D --> E["TechDocs backend"]
  E --> F["Docs page in browser"]
```

If editing `docs/index.md` leaves old content on the portal, inspect build/publish execution, refresh cadence, storage/cache, and which entity is open. Catalog processing and TechDocs publishing are two separate cycles.

## 8. Hands-On Updating and Observing

To verify you understand each capability's data source, perform two small experiments:

**Experiment A — Catalog:** Update `metadata.description` on `demo-payment` from "Simulated service..." to "Updated simulated service". Wait for Catalog re-ingestion or trigger the environment's supported refresh mechanism; reload the entity. Verify the updated description. Do not change `metadata.name`, as that defines entity identity.

**Experiment B — TechDocs:** Add a line "This is updated version 2" to `docs/index.md`. If the backend uses a local builder, confirm the generator rebuilds; if using a CI publisher, run the publish pipeline per team workflow. Reopen the Docs page and verify the content.

When Catalog updates while Docs has not changed yet, do not assume either is broken: they may operate on different refresh schedules and storage backends.

## 9. Common Errors and Troubleshooting Sequence

| Symptom | Check First | Resolution |
|---|---|---|
| `demo-payment` missing | Catalog locations, source path, backend logs | Fix target relative to where backend runs and check ingestion errors |
| Owner link fails to open | Group not ingested or wrong ref | Register `group.yaml`, check `group:default/platform-team` |
| Entity conflict | Two sources provide the same kind/namespace/name | Pick one authoritative source and remove duplicate registration |
| Template missing in Create | Template not ingested, blocked by rules, or Scaffolder frontend missing | Check Template in Catalog, plugins, and routes |
| Form refuses to submit | `required` or `pattern` failed validation | Use `demo-reporting` |
| Task fails with `Unknown action` | Backend lacks `debug:log` | Inspect Scaffolder action registry |
| Task submitted but incomplete | Worker still running or step failed | Open task logs/status; do not infer outcome from Task ID |
| Docs tab missing | Missing annotation or frontend TechDocs content | Check entity metadata and frontend plugin |
| Docs 404 | Wrong source, unbuilt/unpublished, or missing storage | Check `dir:.`, `mkdocs.yml`, generator/publisher logs |
| Generator error | Docker/MkDocs/techdocs-core not ready | Check generator environment and versions |
| Docs stale | CI publish hasn't run, old output, or cache | Inspect pipeline and publisher |
| HTTP 401/403 | Missing credentials or insufficient permissions | Check auth and permission policies |
| HTTP 502 / timeout | Backend cannot reach Git/storage/downstream | Inspect networking, DNS, TLS, and backend logs |

Recommended debugging order:

1. In **Browser DevTools → Network**, identify the failing request, URL, method, status, and non-sensitive response.
2. On the **backend**, verify Catalog, Scaffolder, or TechDocs plugins are running with routes registered.
3. By feature: Catalog → location/entity processing; Template → task/step/action; Docs → Markdown source → generator → publisher/storage.
4. For container environments, verify files and network connectivity from **inside the backend environment**. Files on your laptop are not necessarily present inside the container.
5. Check authentication and authorization on the backend. Avoid posting Authorization headers, tokens, cookies, or secrets in support logs.

## 10. Connecting All Three Capabilities into a Self-Service Workflow

The initial sample set lets you read a Component, run a demo task, and read TechDocs. The next step in **DEVOPS_BACKSTAGE** is creating a real service via a Software Template:

```mermaid
flowchart TD
  U["Developer"] --> T["Select Software Template"]
  T --> P["Enter parameters + owner"]
  P --> S["Scaffolder task"]
  S --> F["Generate repository skeleton<br/>catalog-info.yaml + mkdocs.yml + docs/"]
  F --> G["Publish via Git integration"]
  G --> R["Catalog register / ingest"]
  R --> C["Component + owner appear"]
  G --> CI["CI builds and publishes TechDocs"]
  CI --> D["Docs page on entity"]
```

Design considerations when moving to production:

- **Identity and permissions:** which users may create services, assign owners, execute Git actions, and deploy?
- **Least privilege:** Git publishing tokens are provisioned on the backend or in a secret store, never placed in frontend bundles or task logs.
- **Idempotency / duplicate prevention:** submitting the same name twice needs idempotency rules, repository name checks, and clear error messages.
- **Partial failure handling:** if the repository is created yet `catalog:register` fails, you need to recognize the resource already exists and design retry/cleanup mechanisms.
- **Data freshness:** a repo creation task succeeding does not mean Catalog and TechDocs are updated immediately; they have separate ingestion/publishing cycles.
- **Observability:** retain task IDs, error codes, correlation IDs, per-action logs, and pipeline states for end-to-end troubleshooting.

## 11. Completion Checklist

- [ ] Can access the portal and locate Catalog, Create, and Docs (or equivalent routes).
- [ ] `component:default/demo-payment` displays complete name, type, lifecycle, and tags.
- [ ] Owner `group:default/platform-team` has a Group entity and links properly.
- [ ] `template:default/lab-hello-service` appears in Create.
- [ ] Form rejects invalid names and accepts `demo-reporting`.
- [ ] Scaffolder creates a task, executes the `summary` step, and outputs expected logs.
- [ ] TechDocs displays `docs/index.md` and navigates to `runbook.md`.
- [ ] Can explain why Catalog may already have metadata while Docs is still unpublished.
- [ ] Can distinguish a logging demo from a template that generates source code, publishes to Git, and registers entities.
- [ ] No secrets/tokens appear in example YAML, frontend code, or verification logs/screenshots.

**Pass Criteria:** You have UI or log evidence for all three features and can explain their source data, backend processing, and corresponding outputs. If a plugin or TechDocs build environment is missing, document the exact missing component instead of marking success.

## 12. Self-Check Questions

1. How do `metadata.name` and `metadata.title` differ on the Catalog page?
2. Why is seeing `platform-team` in `spec.owner` insufficient to prove the Group entity exists?
3. When a template appears in Create but the task fails during execution, what do you check first?
4. Does `debug:log` create a `demo-reporting` repository? What steps must be added to create one?
5. Why might `docs/index.md` exist yet the Docs page still returns 404?
6. Through which update pipelines do edits to `catalog-info.yaml` versus `docs/index.md` travel?
7. How would you handle a case where a user creates a service successfully yet Catalog registration fails?

## 13. References

- [Backstage — Getting Started](https://backstage.io/docs/getting-started/)
- [Software Catalog — Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Software Catalog — Configuration](https://backstage.io/docs/features/software-catalog/configuration/)
- [Software Templates — Writing Templates](https://backstage.io/docs/features/software-templates/writing-templates/)
- [Software Templates — Built-in Actions](https://backstage.io/docs/features/software-templates/builtin-actions/)
- [TechDocs — Getting Started](https://backstage.io/docs/features/techdocs/getting-started/)
- [TechDocs — CI/CD Setup](https://backstage.io/docs/features/techdocs/configuring-ci-cd/)

> **Version Note:** Backstage spans multiple backend/frontend versions and plugin packaging patterns; verify against your running version, especially for Catalog location registration, Scaffolder action lists, and TechDocs configuration. Examples are designed for sandbox practice and do not cover production publishing pipelines.
