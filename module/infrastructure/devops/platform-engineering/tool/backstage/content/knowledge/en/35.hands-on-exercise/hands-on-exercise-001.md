# Initializing a Backstage Lab and Managing Configuration with Git

## 1. Exercise Objectives

In the **DEVOPS_BACKSTAGE** module, learners build a developer portal with Backstage, combining Software Catalog, ownership metadata, Software Templates, and TechDocs into a self-service experience. This hands-on exercise focuses on initializing a locally runnable Backstage lab, managing configurations and portal definitions with Git, and laying the foundation to extend into plugins, DevOps tools, and identity.

An internal portal often grows rapidly from a trial application into a shared access point for many teams. If configuration exists only on one person's machine, changes are hard to review, hard to reproduce, and easy to lose during upgrades. If secrets or environment-specific configurations are committed into Git, the portal may accidentally expose credentials or connect to the wrong system.

This exercise builds a repeatable workflow:

1. Create a Backstage application from the official initializer.
2. Run the portal locally and verify frontend/backend.
3. Put non-sensitive configuration into Git.
4. Separate configuration by environment and manage secrets outside the repository.
5. Declare the Software Catalog using entity descriptors.
6. Prepare a Software Template and TechDocs in a reviewable structure.
7. Validate configuration, documentation, and the catalog before merging.
8. Set up review rules, ownership, and branch protection.
9. Verify the portal can be rebuilt from a clean repository.

After this lesson, learners can explain the structure of a Backstage app, initialize and run the lab, distinguish shared configuration from environment-specific configuration, manage changes via pull requests, and prepare a minimal catalog entry, template, and TechDocs.

## 2. Lab Architecture and Hands-on Scope

### 2.1. Lab Components

The lab simulates an organization with a Platform Engineering team and a service named `payments-api`. The portal provides:

- **Software Catalog:** catalog of services, systems, APIs, resources, and owners.
- **Metadata ownership:** identifies responsible teams, lifecycles, and dependency relations.
- **Software Templates:** creates new service repositories conforming to organizational standards.
- **TechDocs:** renders technical documentation close to source code.
- **Plugin surface:** integration points for CI/CD, source control, Kubernetes, or observability tools.
- **Identity:** authenticates users and maps identities to groups/roles.

This exercise creates a local app and prepares configuration files, catalog descriptors, a template skeleton, and documentation. Connecting real enterprise systems requires endpoints, permissions, and secrets granted by the organization; do not use production credentials in the lab.

### 2.2. Architecture Diagram

~~~mermaid
flowchart TB
    Dev["Developer"] --> Portal["Backstage Web App"]
    Portal --> Backend["Backstage Backend"]
    Backend --> Catalog["Software Catalog"]
    Backend --> Scaffolder["Software Templates"]
    Backend --> Docs["TechDocs"]
    Backend --> Identity["Identity Provider"]
    Backend --> Integrations["Git / CI / Kubernetes plugins"]
    Git["Git repository"] --> Config["app-config and catalog metadata"]
    Git --> Template["templates/"]
    Git --> Documentation["docs/ and mkdocs.yml"]
    Config --> Backend
    Template --> Scaffolder
    Documentation --> Docs
~~~

A Backstage app is a web application consisting of a frontend and a backend. Plugins are integrated into the app, while catalog entities, templates, TechDocs sources, and configuration can be managed in one or more Git repositories depending on the organizational model.

### 2.3. Lab Conventions

Use the following simulated values:

| Component | Lab Value |
|---|---|
| Portal | backstage-lab |
| Organization | Example Engineering |
| Owning team | platform-engineering |
| Sample service | payments-api |
| System | commerce |
| Environment | local development |
| Repository | backstage-lab |
| Common frontend port | 3000 |
| Common backend port | 7007 |

These ports are common defaults in the app template; check the generated configuration if your project uses different values.

## 3. Preparing the Development Environment

### 3.1. Required Tools

- Git.
- An LTS Node.js version supported by the selected Backstage version.
- Corepack or Yarn according to the project's package manager.
- An editor supporting TypeScript, YAML, and Markdown.
- Terminal.
- A modern web browser.

Docker is useful when the lab needs a database, identity provider, or mock dependencies. It is not required to run the basic local portal.

### 3.2. Checking Versions

Before creating the app, inspect the environment:

~~~bash
node --version
corepack --version
yarn --version
git --version
~~~

Do not pick a Node version solely based on what happens to be installed on your personal machine. Read the `engines` and `packageManager` requirements of the Backstage template you will use. Record the Node, Yarn, and Backstage versions in the lab documentation so team members can reproduce the exact same environment.

### 3.3. Pinning the Toolchain

A shared repository should specify the Node and package manager versions. You can use the organization's Node version config file and the `packageManager` field in the package manifest if supported by the template.

Do not upgrade Node, Yarn, Backstage packages, and plugin versions simultaneously in one large change without reason. When dependencies change, keep the lockfile in Git so installations are reproducible.

### 3.4. Checking Access Permissions

If creating a repository on a Git hosting platform, you need permissions to create the repository and configure branch protection. If practicing locally only, you can create a local Git repository first and connect a remote later.

Do not put access tokens in shell commands saved in history, README files, or CI output. Use an appropriate credential manager or secret store.

## 4. Creating the Backstage Application

### 4.1. Initializing from the App Scaffolder

Backstage provides a tool to create the initial app. In your working directory:

~~~bash
npx @backstage/create-app@latest
~~~

When the tool prompts for the application name, enter **backstage-lab**. The initializer creates the project structure, dependencies, app package, and backend package according to the current version.

For a shared lab or environments requiring reproducibility, record the generator version used. If exact reproduction is needed, use a team-approved generator version instead of always pulling `latest`.

### 4.2. Typical Project Structure

A Backstage app typically has a structure similar to the following; directory names may vary by template and version:

~~~text
backstage-lab/
  app-config.yaml
  app-config.local.yaml
  catalog-info.yaml
  package.json
  yarn.lock
  packages/
    app/
      src/
        App.tsx
        components/
    backend/
      src/
        index.ts
  plugins/
  examples/
  README.md
  .gitignore
~~~

Key meanings:

- `app-config.yaml`: shared default configuration.
- `app-config.local.yaml`: developer machine-specific configuration if the project is configured to load this file.
- `packages/app`: frontend app and routes/plugins wired into the UI.
- `packages/backend`: backend app and backend plugins.
- `plugins`: internal plugins or plugins developed alongside the repository.
- `examples`: sample entities or reference content.
- `yarn.lock`: locks dependencies for reproducible installs.
- `catalog-info.yaml`: metadata for the portal itself if the repository registers it in the catalog.

Do not assume every file is present by default. Inspect the structure generated by the scaffolder and follow the conventions of your project version.

### 4.3. Installing Dependencies

Navigate into the app directory and use the package manager declared by the project:

~~~bash
cd backstage-lab
yarn install
~~~

If the project uses a modern Yarn version, CI may use immutable install mode to detect out-of-sync lockfiles. Choose syntax matching the Yarn release pinned in the repository.

If installation fails, check Node version, package manager, registry, proxy, and native dependency errors before altering package versions.

### 4.4. Running the Portal Locally

~~~bash
yarn dev
~~~

Open the frontend address printed by the terminal, typically `http://localhost:3000`. The backend typically listens on port `7007` in the standard template.

Verify:

- The portal page loads.
- The frontend can call the backend.
- The Catalog page renders.
- There are no critical configuration errors in the terminal.
- The backend does not expose stack traces or secrets to the UI.
- The app can be stopped via an interrupt signal in the terminal.

If the app fails to start, check port conflicts, Node version, dependencies, and config parsing before modifying plugins.

## 5. Managing Configuration with Git

### 5.1. Config as Code Principles

Configuration affecting portal behavior should be reviewed and version-controlled. The repository should contain:

- Non-sensitive default configuration.
- Environment-specific configuration without secrets.
- Catalog locations and entity descriptors.
- Software Template definitions.
- TechDocs source and `mkdocs.yml` configuration.
- Plugin registrations and permission policies.
- Operational documentation, owners, and architecture decisions.

Git provides history, diffs, review, rollback, and reproducibility. Git is not a secret manager. Never commit passwords, OAuth client secrets, signing keys, tokens, private keys, or database credentials.

### 5.2. Initializing the Repository

If the generator did not create a Git repository:

~~~bash
git init
git status
git add .
git commit -m "chore: initialize Backstage lab"
~~~

Before running `add`, inspect `.gitignore` and check for local config files, caches, build outputs, logs, and secrets. Never use `git add -f` to force local files or secrets into the repository.

### 5.3. Splitting Configuration

A common organization pattern:

| File | Purpose | Commit? |
|---|---|---|
| app-config.yaml | Non-sensitive default configuration | Yes |
| app-config.production.yaml | Production configuration without secrets | Yes |
| app-config.local.yaml | Developer machine-specific configuration | Usually no |
| app-config.<environment>.yaml | Environment-specific overlay | Yes if secret-free |
| .env or local secret file | Sensitive values for a personal machine | No |
| catalog-info.yaml | Repository entity metadata | Yes |
| templates/** | Template definitions | Yes |
| docs/**, mkdocs.yml | TechDocs documentation | Yes |

The Backstage config loader can merge multiple config files in the order passed at startup. Do not assume every overlay file is automatically loaded in every command; check the project's start scripts and deployment configuration.

### 5.4. Minimal `app-config.yaml` Example

The following example illustrates basic local configuration. Adjust according to the config schema and installed plugins:

~~~yaml
app:
  title: Backstage Lab
  baseUrl: http://localhost:3000

organization:
  name: Example Engineering

backend:
  baseUrl: http://localhost:7007
  listen:
    port: 7007
  cors:
    origin: http://localhost:3000
    methods: [GET, HEAD, PATCH, POST, PUT, DELETE]
    credentials: true

catalog:
  rules:
    - allow: [Component, System, API, Resource, Location, Group, User]

techdocs:
  builder: local
  generator:
    runIn: local
  publisher:
    type: local
~~~

This is an illustrative configuration for the lab. Backend CORS, CSP, auth, catalog provider, and TechDocs settings must match actual plugin versions. Do not open origins to a wildcard in production merely to work around a CORS error.

### 5.5. Separating Config by Environment

Shared configuration should hold safe defaults. Environment overlays should change only what actually differs:

- Portal Base URL.
- Backend URL.
- CORS origin.
- Catalog provider endpoints.
- TechDocs publisher.
- Auth providers.
- Integrations.
- Logging/observability.
- Feature or plugin settings.

Do not copy the entire `app-config` into each environment if only a few fields differ. Duplicated configuration drifts easily and causes one environment to miss security fixes.

### 5.6. Secrets via Environment Variables or a Secret Manager

When config needs a secret, use environment variable references using Backstage-supported config syntax and inject values from the deployment environment. Do not write real secret values into examples or Git.

~~~yaml
integrations:
  github:
    - host: github.com
      token: <GITHUB_TOKEN_FROM_SECRET_STORE>
~~~

The placeholder in the example must be replaced with the runtime's actual secret reference mechanism, not a literal string. Variable names and injection methods must be consistent across local, CI, and production.

Rules:

- Secrets must never exist in Git history.
- Secrets must never appear in CI logs or config dumps.
- Each environment uses separate credentials.
- Grant least-privilege permissions to tokens.
- Implement rotation and revocation.
- Do not share personal tokens for service runtimes.
- If a secret has been committed, deleting it from the file is not enough; revoke/rotate it and sanitize history per security procedures.

### 5.7. Git Workflow for Config Changes

A config change should follow this flow:

1. Create a branch from `main`.
2. Edit `app-config`, catalog descriptors, or plugin config.
3. Run config validation and linting.
4. Run appropriate app/tests.
5. Review the diff, especially URLs, CORS, auth, catalog locations, and permissions.
6. Open a pull request.
7. CODEOWNERS or Platform team owners review.
8. Merge after checks pass.
9. Deploy configuration from the approved commit.
10. Monitor the portal and record the release reference.

Do not edit production config directly on a server and forget to bring the change back to Git. If an emergency change occurs, create a commit/hotfix and reconcile so Git remains the source of truth.

## 6. Validating and Testing Configuration

### 6.1. Config Schema

Backstage and its plugins declare schemas for their configuration. A wrong key, wrong data type, or missing required field can prevent the backend from starting or break a plugin.

Before merging:

- Verify YAML parsing.
- Validate app/plugin config schemas.
- Check required values per environment.
- Check URLs and ports.
- Check CORS/CSP.
- Verify no literal secrets are present.
- Check config overlays are loaded in the right order.

You can use the Backstage CLI config check command if provided by your project version:

~~~bash
yarn backstage-cli config:check
~~~

Verify the command exists in your project's CLI and run it in the appropriate directory. If the CLI reports an invalid plugin schema or config path, resolve the root cause instead of skipping the check.

### 6.2. Checking Effective Configuration

In development, verify the app actually receives the right config files and environment. If printing config is needed for debugging, do so in a secure environment, filter/redact secrets, and do not save output into CI logs.

Never use a config dump containing secrets as a shared artifact. Also check config precedence to avoid local overrides masking errors in shared files.

### 6.3. Startup Checks

After configuration changes:

1. Start the backend.
2. Inspect startup logs.
3. Verify plugins initialized.
4. Open the frontend.
5. Check requests to the backend.
6. Open the Catalog and related pages.
7. Verify there are no authorization or integration errors.
8. Check the health endpoint per the app's documentation.

An app starting up does not mean every integration connected successfully. Test each plugin or catalog provider individually.

## 7. Putting the Software Catalog into Git

### 7.1. What Is an Entity Descriptor?

The Software Catalog stores metadata about software and its relationships. An entity descriptor is typically a YAML file named `catalog-info.yaml` placed in a component's repository or provided via a catalog location.

An entity requires an identifier, kind, metadata, and spec matching the kind's schema. The owner should reference a valid User or Group entity.

### 7.2. Example `payments-api` Component

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  description: Payment processing API for the commerce system
  annotations:
    github.com/project-slug: example-org/payments-api
    backstage.io/techdocs-ref: dir:.
  tags:
    - payments
    - backend
spec:
  type: service
  lifecycle: production
  owner: group:default/platform-engineering
  system: commerce
  dependsOn:
    - resource:default/payments-database
~~~

This example requires the Group, System, and Resource to be registered in the catalog. If referenced entities do not exist yet or have the wrong namespace, the catalog may display unresolved relations.

### 7.3. Declaring Group and System

An owning team needs a valid Group entity. Example:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: platform-engineering
  description: Team building and operating the developer platform
spec:
  type: team
  profile:
    displayName: Platform Engineering
  children: []
~~~

A System describes a collection of components sharing a common purpose:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: System
metadata:
  name: commerce
  description: E-commerce system
spec:
  owner: group:default/platform-engineering
~~~

If using an Identity Provider or organizational catalog provider, clearly establish the source of truth for Users/Groups. Avoid manually declaring duplicate entities alongside IdP-synced data.

### 7.4. Registering Locations

Entities can be registered via the Catalog UI in the lab or by configuring catalog locations pointing to approved files/repositories. In real environments, prefer source control as the source of truth and restrict who is permitted to register locations.

Catalog locations should only point to trusted repositories. Do not let users arbitrarily register external URLs if policy forbids it; doing so can introduce uncontrolled entities or data sources into the portal.

### 7.5. Ownership Metadata Must Carry Real Accountability

An owner should not be an isolated individual name or a non-existent group. Ensure:

- Groups have owners and maintained memberships.
- Components have clear owners.
- Systems have owners.
- Lifecycles match actual operational status.
- Dependency relations reflect the architecture.
- Metadata is updated when teams or services change.

The Catalog is only useful when data is maintained and governed by a review process.

## 8. Preparing a Software Template

### 8.1. What Problem Do Templates Solve?

Software Templates help developers create services conforming to organizational standards without having to remember every step manually:

- Creating a repository from a skeleton.
- Creating source and documentation structure.
- Adding `catalog-info.yaml`.
- Adding a sample pipeline.
- Applying owner, lifecycle, and system.
- Registering the component in the catalog.

Templates should not embed tokens or administrative privileges. Publish actions must be configured with an appropriately scoped backend identity.

### 8.2. Template Structure

~~~text
templates/
  node-service/
    template.yaml
    skeleton/
      catalog-info.yaml
      package.json
      README.md
      mkdocs.yml
      docs/
        index.md
~~~

The template descriptor defines the form, input validation, and scaffolder steps. The skeleton contains files rendered to create the new repository.

### 8.3. Minimal Template Descriptor Example

~~~yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: node-service
  title: Node.js Service
  description: Create a Node.js service following internal standards
spec:
  owner: group:default/platform-engineering
  type: service
  parameters:
    - title: Service information
      required:
        - name
        - owner
      properties:
        name:
          title: Service name
          type: string
          pattern: '^[a-z0-9-]+$'
        owner:
          title: Owner group
          type: string
          ui:field: OwnerPicker
  steps:
    - id: fetch
      name: Create source from skeleton
      action: fetch:template
      input:
        url: ./skeleton
        values:
          name: payments-api
  output:
    text:
      - title: Source created
        content: Check scaffolder output and register the repository in the catalog.
~~~

This is a skeleton illustrating structure, not a complete publishing template. In a real template, input values must be passed from `parameters`, validated, and then used with installed, configured, and authorized repository publish and catalog register actions. Never hardcode a service name like the example into a production template.

### 8.4. Guardrails for Templates

- Validate repository names and namespaces.
- Owner must be an allowed Group.
- Publish only to allowlisted organizations/repository hosts.
- Do not let users input arbitrary action URLs or scripts.
- Do not put secrets into the skeleton.
- Do not allow templates to grant admin privileges.
- Attach `catalog-info.yaml` and proper TechDocs annotations.
- Record template version/owner.
- Test templates using a trial repository before publishing organization-wide.

## 9. Preparing TechDocs

### 9.1. Documentation Close to Source Code

TechDocs turns Markdown documentation in a repository into a site displayed by Backstage. This approach ensures documentation evolves with code changes and can be reviewed via pull requests.

A common structure:

~~~text
payments-api/
  catalog-info.yaml
  mkdocs.yml
  docs/
    index.md
    architecture.md
    operations.md
    troubleshooting.md
~~~

### 9.2. `mkdocs.yml` Configuration

~~~yaml
site_name: Payments API
nav:
  - Overview: index.md
  - Architecture: architecture.md
  - Operations: operations.md
  - Troubleshooting: troubleshooting.md
plugins:
  - techdocs-core
~~~

Docs content should include owner, local run instructions, dependencies, dashboards, alerts, and recovery procedures. Do not put secrets, unnecessary private endpoints, or customer data into documentation.

### 9.3. Catalog Annotation

The Component needs a TechDocs annotation pointing to the docs source. In the Catalog section example, the `dir:.` annotation indicates that documentation resides in the same repository and is retrieved according to the configured publisher/build pipeline.

Ensure the TechDocs generator, publisher, and backend reader all point to the correct storage location. The local publisher is convenient for labs, but should not be used by default for multi-replica production without shared storage and proper retention.

### 9.4. Building and Checking Documentation

- Verify Markdown links.
- Verify navigation.
- Build TechDocs using the project-configured generator.
- Verify the TechDocs plugin displays the index and reader.
- Check read permissions for documentation if it contains internal content.
- Verify artifacts are published to the right location.

Do not mark documentation complete just because Markdown files exist in Git; verify that the build succeeds and the portal can read them.

## 10. Identity and DevOps Tool Integrations

### 10.1. Authentication Differs from Ownership

Authentication determines who the user is. Catalog ownership describes which team is responsible for a component. They are related, but do not replace each other.

A user who logs in successfully is not necessarily allowed to run every template or view all data. Likewise, a Group in the catalog does not automatically prove IdP membership without a synchronization/mapping mechanism.

### 10.2. Preparing an Identity Provider

In the lab:

- Use a development provider appropriate for the template or a sandbox IdP.
- Create test users/groups.
- Verify identity mapping and namespaces.
- Do not use guest access in production.
- Do not put client secrets into Git.
- Test sessions, logout, and callback URLs.

When integrating OIDC or another provider, use the provider module matching your installed Backstage version and backend setup. Verify redirect URI, issuer, audience, client ID, secret, and claim mapping.

### 10.3. Git Hosting Integration

Git integration can support reading repositories, importing the catalog, publishing templates, and showing source links. Tokens should:

- Belong to a service account or app identity.
- Have least-privilege permissions.
- Be scoped to specific organizations/repositories where possible.
- Be stored in a secret manager.
- Have expiration/rotation.
- Never use a developer's personal token for runtime.

### 10.4. CI/CD and Kubernetes Integrations

CI/CD plugins can show pipeline status; the Kubernetes plugin can show workload metadata. Before enabling:

- Identify API endpoints and authentication.
- Grant read-only permissions when only observability is needed.
- Restrict namespaces/clusters.
- Avoid exposing Secrets or workload environment variables.
- Enable auditing.
- Verify sensitive data does not appear in the UI.
- Clarify which actions are view-only and which can mutate systems.

The portal is a centralized access plane. A plugin with overly broad permissions increases the blast radius; grant backend plugin permissions following least privilege.

## 11. Plugin Extensions and Frontend/Backend Structure

### 11.1. What Does a Plugin Include?

A Backstage plugin can include frontend, backend, API contracts, config schemas, and permission integrations. Not every plugin needs a backend; not every frontend plugin should be allowed to call external systems directly.

Scaffold plugins using the CLI and conventions of your app version. Keep plugin code modular so it can be tested, reviewed, and upgraded independently.

### 11.2. Frontend Routes and Entity Pages

Frontend plugins are typically attached to app routes or entity page tabs/cards. When adding a plugin:

- Check package version compatibility.
- Import the right extension.
- Register the route.
- Verify navigation.
- Check permissions/visibility.
- Verify empty/loading/error states.
- Never bundle credentials into the frontend.

### 11.3. Backend Plugins

Backend plugins are where secrets, service credentials, APIs, and policies are integrated. Ensure:

- Use a config schema.
- Authenticate callers.
- Enforce authorization.
- Restrict outbound network calls.
- Apply bounded timeouts/retries.
- Redact logs.
- Never expose raw secrets or internal stack traces.
- Provide appropriate health/metrics.

### 11.4. Plugin Review Process

1. Define the use case and owner.
2. Check plugin source, license, and maintenance status.
3. Check dependency compatibility.
4. Review permissions and outbound calls.
5. Inspect config schema.
6. Run unit/integration tests.
7. Test in the lab.
8. Add docs and runbooks.
9. Merge via pull request.
10. Monitor after deployment.

## 12. CI Checks for the Backstage Repository

### 12.1. Recommended Checks

- Install dependencies from the lockfile.
- TypeScript compile/type check.
- Lint.
- Unit tests.
- Config schema check.
- YAML parsing.
- Catalog entity validation.
- Template validation.
- TechDocs build.
- Dependency/security scanning per policy.
- Frontend/backend builds.
- Secret scanning.

Not every check must run on every commit if cost is high. Fast checks can run on pull requests, with full builds on merge/release.

### 12.2. Conceptual Sample Pipeline

~~~yaml
name: backstage-checks
on:
  pull_request:
    branches: [main]
jobs:
  validate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Set up Node
        uses: actions/setup-node@v4
        with:
          node-version-file: .nvmrc
      - name: Enable package manager
        run: corepack enable
      - name: Install dependencies
        run: yarn install --immutable
      - name: Lint
        run: yarn lint
      - name: Unit tests
        run: yarn test --watchAll=false
      - name: Backstage config validation
        run: yarn backstage-cli config:check
~~~

This pipeline is a reference template. Adjust according to the Node/Yarn versions and scripts generated in your repository. Different projects have different test or build scripts. Do not copy a pipeline into production without verifying action versions, permissions, package manager, and secret exposure.

### 12.3. Branch Protection

The main branch should require:

- Pull requests.
- Owner reviews.
- Required status checks.
- No arbitrary force pushes.
- No direct commits from uncontrolled bots.
- CODEOWNERS for `app-config`, catalog, templates, and permission policies.
- Auditing for production configuration changes.

Conceptual CODEOWNERS example:

~~~text
/app-config*.yaml        @example-org/platform-engineering
/catalog/                @example-org/platform-engineering
/templates/              @example-org/platform-engineering
/packages/backend/       @example-org/platform-engineering
~~~

Replace organization/team with actual team slugs and verify that the Git host has CODEOWNERS review enabled.

## 13. Change Management and Configuration Rollback

### 13.1. A Config Change Is a Release Change

Changing `app-config` can prevent the portal from starting, drop catalog sources, or widen permissions. Therefore, config changes require:

- Diff review.
- Schema validation.
- Owner approval.
- Environment scoping.
- Release references.
- Post-deploy verification.
- Rollback commit or config revision.

### 13.2. Rollback with Git

If a config change causes an outage:

1. Identify the offending commit.
2. Assess impact and secret rotation needs.
3. Revert the commit or create a reviewed hotfix.
4. Re-run validation.
5. Deploy the approved config revision.
6. Verify backend startup and plugin behavior.
7. Record incident/release evidence.

Do not rely on `git revert` to remediate an exposed secret; secrets must be revoked/rotated separately.

### 13.3. Avoiding Config Drift

Config drift occurs when local, staging, and production have unintended divergent values. Reduce drift through:

- Shared defaults.
- Small environment overlays.
- Secret injection outside Git.
- Versioned configuration.
- CI validation.
- Runtime config inventory.
- Periodic diffs between desired and actual states.
- No direct edits on servers without reconciliation.

## 14. Hands-on Exercise: Building the Portal and Managing Config via Pull Request

### Objective

Create a local Backstage app, put basic configuration into Git, register a Component and Group, prepare a template skeleton and TechDocs, and practice config changes through branches/PRs.

### Preparation

- LTS Node compatible with the chosen Backstage release.
- Corepack/Yarn per project.
- Git.
- Fresh Backstage app.
- Local repository or sandbox Git host.
- Simulated users/groups.
- No production secrets.

### Step 1 — Initialize the App

1. Run `create-app`.
2. Name it `backstage-lab`.
3. Install dependencies.
4. Run `yarn dev`.
5. Open the portal.
6. Check frontend/backend and terminal logs.
7. Document Node/Yarn/Backstage versions in the lab README.

### Step 2 — Put Config into Git

1. Inspect `app-config.yaml`.
2. Create local config if needed and verify it is ignored.
3. Separate base URL, CORS, and plugin settings by environment.
4. Remove literal secrets from config.
5. Add a README describing required environment variables.
6. Run config check.
7. Restart the app and verify config loads.
8. Commit non-sensitive configuration.

### Step 3 — Create Catalog Entities

1. Create Group `platform-engineering`.
2. Create System `commerce`.
3. Create Component `payments-api`.
4. Assign owner and system.
5. Add repository and TechDocs annotations.
6. Register the catalog location.
7. Check entity pages and relations.
8. Fix references if owner/system are unresolved.

### Step 4 — Prepare a Software Template

1. Create directory `templates/node-service`.
2. Create `template.yaml`.
3. Create skeleton containing README, package manifest, and `catalog-info`.
4. Add owner input and validation.
5. Check whether publish/register actions are configured in the lab.
6. Test the template with a sandbox repository.
7. Verify the created component appears in the catalog.

If publisher actions are not configured yet, stop at validating the form and fetching the skeleton; do not assume the template has successfully published a repository.

### Step 5 — Prepare TechDocs

1. Create `docs/index.md` and `operations.md`.
2. Create `mkdocs.yml`.
3. Add the TechDocs annotation to the Component.
4. Run the generator/build per lab config.
5. Verify docs are published and displayed in the portal.
6. Check links and navigation.

### Step 6 — Practice Git Review

1. Create branch `feature/catalog-and-docs`.
2. Change the description or owner of the component.
3. Run YAML/config validation.
4. Review `git diff`.
5. Open a pull request.
6. Request owner review.
7. Merge after checks pass.
8. Verify the portal reflects the new metadata.
9. If a configuration causes an error, revert in a separate branch and re-verify.

### Results Log Table

| Item | Evidence | Result |
|---|---|---|
| App startup | Terminal and portal URL | |
| Toolchain | Node/Yarn versions | |
| Config managed by Git | Commit and diff | |
| No secrets in Git | Secret scan/review | |
| Catalog Group/System/Component | Entity pages and relations | |
| Owner metadata | Valid Group reference | |
| Template | Form and skeleton output | |
| TechDocs | Build and portal reader | |
| CI checks | Pipeline result | |
| Config rollback | Revert commit and portal health | |

### Analysis Questions

- Why should shared configuration be managed with Git?
- Which files should be committed and which must be ignored?
- Why does Git not replace a secret manager?
- How do you prevent `app-config.local` from masking errors in shared config?
- What entity kinds should a catalog owner reference?
- Why does a Group in the catalog not automatically imply membership in the IdP?
- How should templates restrict repository hosts and owners?
- If TechDocs builds successfully but the portal does not display it, what should you check?
- What permissions does a backend plugin need to call external systems?
- When production config fails, how do rollback and secret rotation differ?

### Completion Criteria

- The Backstage app is created and runs locally.
- Toolchain and lockfile are documented.
- Non-sensitive config is managed with Git.
- Local secrets/config are not committed.
- Config validation and startup checks pass.
- Catalog contains Group, System, and Component with valid owners.
- Template skeleton validates and produces sample source.
- TechDocs builds and renders in the portal.
- Git pull requests have reviews and checks.
- Config can be rolled back via commit/revert with verified portal health.

## 15. Common Troubleshooting

| Symptom | Possible Cause | What to Check |
|---|---|---|
| App fails to start | Incompatible Node/Yarn or invalid config | Versions, terminal logs, config check |
| Port already in use | Another app occupies the port | Check processes and port mappings |
| Frontend cannot reach backend | Base URL/CORS/backend not running | Browser network tab, backend logs |
| Catalog entity missing | Location not registered or parse error | Catalog processing status and YAML |
| Owner unresolved | Group/User missing from catalog or wrong namespace | Entity reference and org provider |
| Template fails to run | Action not installed/configured or invalid input | Scaffolder task logs |
| Template publish denied | Token lacks permission or host not allowlisted | Backend logs and integration scope |
| TechDocs blank | Wrong annotation, generator, or publisher | TechDocs build logs and entity annotation |
| Git CI differs from local | Toolchain/lockfile/config drift | Node/Yarn versions and env overlays |
| Runtime secret missing | Environment variable not injected | Secret store and deployment environment |
| Plugin not showing | Route/extension not wired or version mismatch | App route registration and package tree |
| Blocked by CORS | Origin does not match config | Browser console and backend CORS config |

Do not fix issues by disabling entire security policies or opening wildcard origins. Identify the exact failing layer and make the smallest necessary change.

## 16. Checklist Before Sharing the Backstage Lab

### Toolchain and Source

- [ ] Node version is compatible with the Backstage release.
- [ ] Package manager and lockfile are pinned.
- [ ] README contains setup/run instructions.
- [ ] Project installs cleanly from a fresh repository.
- [ ] Caches, build outputs, or local state are not committed.

### Configuration

- [ ] Shared `app-config` contains no secrets.
- [ ] Local config is ignored.
- [ ] Environment overlays are loaded intentionally.
- [ ] CORS/CSP are scoped per environment.
- [ ] Config schema validation is run.
- [ ] Config dumps containing secrets are never logged.

### Catalog and Templates

- [ ] Entities have valid `name`/`kind`/`spec`.
- [ ] Owner Group exists and carries accountability.
- [ ] System/Resource relations are valid.
- [ ] Catalog locations come from trusted sources.
- [ ] Templates have owners, validation, and host allowlists.
- [ ] Templates contain no credentials.

### TechDocs and Plugins

- [ ] `mkdocs.yml` and docs are managed with Git.
- [ ] TechDocs build and reader work.
- [ ] Plugin versions are compatible.
- [ ] Backend plugins follow least privilege.
- [ ] Logs and UI do not leak sensitive data.

### Git and Operations

- [ ] Pull requests require reviews.
- [ ] CODEOWNERS/branch protection are configured.
- [ ] CI runs lint/test/config validation.
- [ ] A config rollback procedure exists.
- [ ] Secrets have rotation and owners.
- [ ] Handover includes dashboards/runbooks if the lab is deployed for shared use.

## 17. Self-Assessment

Learners complete the exercise when they can rebuild the Backstage lab from the repository, explain which configurations belong in Git versus a secret store, register catalog entities with valid ownership, validate templates, and build TechDocs.

**Pitfalls to avoid:** committing local config or secrets; using long-lived personal tokens for the backend; editing production config outside Git; skipping config schema checks; declaring non-existent owners; opening arbitrary catalog locations; allowing templates to publish to uncontrolled hosts; and treating a successful portal startup as proof that all plugins/integrations work.

The end result is a reproducible, reviewable, and extensible Backstage lab: configuration is versioned, secrets live outside Git, metadata has owners, templates have guardrails, TechDocs lives alongside source, and integrations are added through controlled workflows.
