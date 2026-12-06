# Defining Ownership and Processes for Updating Documentation Alongside Software Changes

## 1. Objective and context

TechDocs brings technical documentation into the same software discovery experience in Backstage. However, being able to create a documentation page does not guarantee that someone is accountable for it, that it matches the running software version, or that it gets updated when APIs, configurations, and operational procedures change.

A service may be developed by multiple teams, yet there must be one point of ultimate accountability for the service's documentation. When software changes are proposed, the team needs to determine which documents are affected, who must update them, who approves them, and how to verify the new documentation version builds and publishes cleanly.

This lesson belongs to the **TechDocs** chapter of module `DEVOPS_BACKSTAGE`, focusing on documentation lifecycle governance under the docs-like-code model:

- Identifying owners using Software Catalog and team responsibility conventions.
- Linking documentation to the right entity and repository via TechDocs annotations.
- Updating documentation alongside software changes via pull requests.
- Validating, building, and publishing documentation in CI/CD.
- Tracking freshness, periodic reviews, and handling documentation when software changes or retires.

After this lesson, you can:

1. Distinguish the software owner from documentation authors/reviewers.
2. Use `spec.owner`, `backstage.io/techdocs-ref`, `backstage.io/techdocs-entity`, and `backstage.io/techdocs-entity-path` for their intended purposes.
3. Organize `docs/`, `mkdocs.yml`, and `catalog-info.yaml` in a repository.
4. Design a documentation update workflow tied to pull requests and code changes.
5. Build pipelines to validate, generate, and publish TechDocs.
6. Verify the published documentation version corresponds to the merged commit.
7. Manage periodic reviews, ownership transfers, and documentation for deprecated services.

## 2. Documentation ownership in Software Catalog

### 2.1. The owner is the ultimate point of accountability

In the Catalog, `spec.owner` is the entity reference of a User or Group with ultimate responsibility for the Component. Backstage defines the owner as the entity responsible and authorized to develop and maintain the component, as well as the contact point for incidents or feature requests.

Example:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-api
  description: Payment processing API
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-platform
  system: payment-platform
```

The owner should usually be a Group representing the team with long-term responsibility, rather than an individual who might change teams or leave the organization. Individuals can still serve as authors, maintainers, or reviewers in Git workflows.

`spec.owner` establishes an `ownedBy` relation from the Component to the Group/User and the inverse `ownerOf` relation. Users can use the Catalog to find the responsible team, though this field primarily serves ownership and discovery. It **does not automatically grant access permissions or authorization** in runtime systems.

### 2.2. Distinguishing owner, author, and reviewer

A clear documentation workflow separates these roles:

| Role | Responsibility |
| --- | --- |
| Software owner (`spec.owner`) | Holds ultimate accountability for the accuracy, completeness, and maintainability of service documentation |
| Documentation maintainer | Coordinates doc structure, navigation, style, and review cycles |
| Author | Updates content for specific changes |
| Reviewer/approver | Verifies content, technical accuracy, and operability before merge |
| Platform/TechDocs maintainer | Maintains engines, pipeline templates, storage, publish permissions, and shared guidelines |

One person may wear multiple hats. For critical services, require at least one reviewer distinct from the author to reduce the risk of inaccurate documentation or missing operational perspectives.

### 2.3. Assigning by documentation type

Not every page needs the same reviewer. Agree on a matrix:

| Documentation group | Primary content owner | Additional reviewer |
| --- | --- | --- |
| Architecture overview, domain, and dependencies | Service owner/tech lead | Architect or owner of dependent systems |
| API contracts, events, and schemas | API owner | Consumer/producer team |
| Installation, configuration, and deployment | Service maintainer | Platform/DevOps |
| Runbooks, alerts, and incident response | On-call/service owner | SRE or operations |
| Security, secrets, and access permissions | Security champion/service owner | Security team when changes carry risk |
| Development and testing guides | Codebase maintainer | Another developer on the team |

This matrix is an organizational operating convention, not a metadata field inferred by TechDocs. Reviewers can be enforced via `CODEOWNERS`, branch protection, or pull request rules in the Git provider.

### 2.4. When ownership changes

When transferring service ownership:

1. Confirm the new Group has people and capacity to maintain the software.
2. Update `spec.owner` in `catalog-info.yaml`.
3. Transfer maintainer/reviewer roles for the docs directory and CI config files.
4. Update `CODEOWNERS`, review schedules, and on-call contacts if applicable.
5. Re-run the pipeline to confirm documentation still builds and publishes.
6. Record the handover date along with documents needing re-review.

Never leave owner pointing to a deleted Group or one no longer responsible. If the Catalog cannot resolve the owner reference, readers struggle to determine who must fix outdated content.

## 3. Linking an entity to its TechDocs source

### 3.1. Minimal repository structure

For documentation co-located in the service repository, a common structure is:

```text
payment-api/
├── catalog-info.yaml
├── mkdocs.yml
└── docs/
    ├── index.md
    ├── architecture.md
    ├── api.md
    ├── configuration.md
    └── operations/
        ├── deployment.md
        └── incident-response.md
```

- `catalog-info.yaml` declares the entity and owner.
- `mkdocs.yml` defines site name, navigation, and plugins.
- `docs/` holds Markdown and images.
- `docs/index.md` is the minimal entry point of the site.

The `docs` folder can be renamed via MkDocs's `docs_dir` config; examples in this lesson use the default name for consistency.

### 3.2. backstage.io/techdocs-ref

The `backstage.io/techdocs-ref` annotation tells TechDocs where to fetch source to build documentation. When docs sit in the same repository and directory as `catalog-info.yaml`, the typical value is:

```yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:.
```

`dir:.` represents the descriptor's current directory. When source docs live in another location, the annotation can use a location reference URL matching SCM integration, e.g. `url:https://github.com/acme/platform-docs/tree/main/payment-api`.

Keep source docs in the service's own repository when content describes that service's APIs, configuration, deployment, and operations. This lets code and documentation changes be reviewed, merged, and versioned together.

### 3.3. backstage.io/techdocs-entity and techdocs-entity-path

In some organizations, multiple Components belong to one monorepo or share one documentation set. An entity can then reference TechDocs owned by another entity:

```yaml
metadata:
  annotations:
    backstage.io/techdocs-entity: component:default/platform-handbook
```

`backstage.io/techdocs-entity` points to the entity owning the external TechDocs site. This lets multiple entities share a single documentation source without duplicating content or building the same docs repeatedly.

The site-owning entity must also be registered in the Catalog with an accountable owner:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: platform-handbook
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: documentation
  lifecycle: production
  owner: group:default/platform-engineering
```

In this example, Platform Engineering holds ultimate accountability for the shared documentation set. Components reference the site via platform-handbook's entity reference; referencing does not alter the Component's own owner.

To open directly to a subfolder inside the owning entity's site, also use `backstage.io/techdocs-entity-path`:

```yaml
metadata:
  annotations:
    backstage.io/techdocs-entity: component:default/platform-handbook
    backstage.io/techdocs-entity-path: /services/payment-api
```

Do not set `techdocs-entity` merely to indicate the organizational owner of the documentation. Accountable ownership is still declared with `spec.owner`; `techdocs-entity` is a link to the entity owning the TechDocs content.

### 3.4. Distinguishing related fields

| Field | Question answered |
| --- | --- |
| `spec.owner` | Which group/individual holds ultimate accountability for the Component? |
| `backstage.io/techdocs-ref` | Where does TechDocs fetch documentation source? |
| `backstage.io/techdocs-entity` | Which entity owns the shared TechDocs site? |
| `backstage.io/techdocs-entity-path` | At which path in the shared site does the Component's content live? |
| `backstage.io/source-location` | Where does the Component's source code live? |

These fields do not replace one another. `source-location` refers to the source code repository; `techdocs-ref` refers to where documentation is built from. The two locations may be identical or different depending on repository layout.

## 4. Organizing content and navigation with MkDocs

### 4.1. Creating mkdocs.yml

Example configuration:

```yaml
site_name: Payment API
site_description: Development, deployment, and operations guide for Payment API

nav:
  - Overview: index.md
  - Architecture: architecture.md
  - API: api.md
  - Configuration: configuration.md
  - Operations:
      - Deployment: operations/deployment.md
      - Incident response: operations/incident-response.md

plugins:
  - techdocs-core
```

`techdocs-core` provides plugin settings needed for TechDocs. In some Backstage setups, the backend automatically adds this plugin if missing; however, declaring it explicitly in the repository keeps local/CI builds consistent and legible.

### 4.2. Writing index.md for reader needs

The home page should quickly answer:

- What problem does this service solve?
- Who owns it and which team to contact?
- Where to start developing or running locally?
- Which pages hold API, dependencies, and architecture?
- When production has an incident, which runbook should be opened?

Example:

```markdown
# Payment API

Payment API accepts and processes payment requests for the system.

## Owner

- Team: Payments Platform
- Catalog entity: component:default/payment-api

## Getting Started

- [Environment configuration](configuration.md)
- [Architecture overview](architecture.md)
- [API contract](api.md)

## Operations

- [Deployment](operations/deployment.md)
- [Incident response](operations/incident-response.md)
```

### 4.3. Keeping navigation aligned with workflows

Navigation should be organized around reader tasks: development, integration, deployment, operations, and security. Avoid overly deep menus or leaving key files discoverable only through search.

When adding, renaming, or deleting a page:

- Update `nav` in `mkdocs.yml`.
- Fix all internal links pointing to the old page.
- Verify images, downloadable files, and snippets.
- Confirm the home page still links to commonly used guides.

## 5. Workflow for updating docs alongside software changes

### 5.1. Including documentation in the same pull request

When a code change alters how others develop, integrate with, or operate a service, updating documentation in the same pull request is easiest to review. Reviewers see the code and its corresponding description at the same revision.

A pull request modifying an API endpoint should simultaneously update:

- API reference or OpenAPI definition.
- Request/response examples.
- Authentication, error codes, and rate limits if changed.
- Consumer migration guide if there is a breaking change.
- Runbooks/alerts if operations or diagnostics changed.

You do not need a new page for every commit. The goal is for documentation to reflect the behavior, contracts, and procedures users actually need to know.

### 5.2. Matrix of changes and documents to review

| Software change | Documentation to review |
| --- | --- |
| API endpoint, request/response, event schema | API reference, integration examples, migration guide |
| Configuration, environment variables, secrets | Configuration, installation, security |
| Database schema or data migration | Data model, migration, backup/restore, troubleshooting |
| Dependencies, service topology, network | Architecture, dependency map, deployment |
| Container image, manifests, Helm values | Build, release, deployment, rollback |
| Alerts, metrics, logs, or SLOs | Monitoring, alert runbooks, incident response |
| Authentication, authorization, roles | Security, access setup, operational runbooks |
| Behavior or business rule changes | Overview, user guide, API behavior, examples |
| Deprecation or removal | Deprecation notice, migration path, release notes |

This matrix can serve as a checklist in pull request templates. If a change does not affect documentation, the author should briefly explain why no update is needed so reviewers understand.

### 5.3. Pull request workflow

A standard workflow:

1. Author identifies which documentation is affected by the change.
2. Author updates Markdown, images, `mkdocs.yml`, and needed metadata.
3. CI runs linting, link checks, and TechDocs build.
4. Code reviewers verify software behavior.
5. Owner or documentation reviewer checks content, examples, and operational instructions.
6. Pull request is only merged once required checks pass.
7. Once the commit merges into the release branch, the pipeline publishes TechDocs.
8. Owner inspects the published page on Backstage and confirms links, navigation, images, and key content.

For emergency changes, a runbook may be updated immediately after incident resolution, but a follow-up must bring the content back into the repository and standard review workflow.

### 5.4. Using CODEOWNERS or equivalent review mechanisms

Example `CODEOWNERS`:

```text
/docs/                         @acme/payments-platform
/docs/operations/              @acme/sre
/docs/security/                @acme/security-champions
/mkdocs.yml                    @acme/payments-platform
/catalog-info.yaml             @acme/platform-engineering
```

This is illustrative GitHub syntax; for GitLab, Bitbucket, or other systems, configure corresponding approval rules. Ensure documentation owners can be requested for review, rather than relying on an individual account that may have left the team.

## 6. Automating TechDocs checks, build, and publish

### 6.1. Distinguishing build and publish

CI/CD workflows typically contain these steps:

1. Check out source commit.
2. Install `@techdocs/cli`, MkDocs, and dependent plugins.
3. Validate structure and links.
4. Generate static site via TechDocs CLI.
5. Publish site to storage.
6. Backstage `techdocs-backend` reads static files from storage for TechDocs Reader to display.

In production, the Backstage-recommended architecture is building docs in CI/CD and publishing to cloud storage such as S3, GCS, or Azure Blob Storage. `techdocs-backend` only needs storage read permissions; CI/CD needs write permissions to publish.

### 6.2. Configuring builder and publisher

For external production builds:

```yaml
techdocs:
  builder: 'external'
  publisher:
    type: 'awsS3'
    awsS3:
      bucketName: ${TECHDOCS_S3_BUCKET}
```

The example above illustrates AWS S3; detailed credentials and publisher configuration depend on the provider in use. When `builder` is `external`, `techdocs-backend` only fetches docs already built/published by CI, without rebuilding when users open pages.

`local` mode suits out-of-the-box testing or development environments. For multi-replica production systems, external storage keeps sites independent of individual pod filesystems and prevents backend instances from serving different doc versions.

### 6.3. Generate and publish pipeline

Core commands:

```bash
# Preview documentation in a Backstage-like environment
npx @techdocs/cli serve

# Generate site from current repository
npx @techdocs/cli generate --no-docker --source-dir . --output-dir ./site

# Publish site for Catalog entity
npx @techdocs/cli publish \
  --publisher-type awsS3 \
  --storage-name "$TECHDOCS_S3_BUCKET" \
  --entity default/Component/payment-api \
  --directory ./site \
  --skip-if-unchanged
```

`generate` creates the static site and a content hash to identify content. `publish --skip-if-unchanged` can skip upload if output is unchanged. The entity triplet must match the Catalog entity's `namespace/kind/name`; do not substitute display name or repository URL.

### 6.4. Triggering CI on changes

Pipelines can run when:

- `docs/**` changes.
- `mkdocs.yml` changes.
- `catalog-info.yaml` changes.
- Source files affecting contracts or procedures described in docs change.

If a pipeline triggers only on `docs/**`, API or configuration changes needing doc updates can be missed. A safe option is running TechDocs validation/build on every pull request into the main branch; publish only runs after merge or release.

Abbreviated GitHub Actions example:

```yaml
name: Validate and publish TechDocs

on:
  pull_request:
    paths:
      - 'docs/**'
      - 'mkdocs.yml'
      - 'catalog-info.yaml'
      - 'src/**'
      - 'openapi/**'
      - 'config/**'
      - 'deploy/**'
      - 'helm/**'
      - '.github/workflows/**'
  push:
    branches: [main]

jobs:
  techdocs:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-node@v4
        with:
          node-version: 22

      - uses: actions/setup-python@v5
        with:
          python-version: '3.x'

      - name: Install TechDocs tools
        run: |
          npm install --global @techdocs/cli
          python -m pip install 'mkdocs-techdocs-core==1.*'

      - name: Build documentation
        run: techdocs-cli generate --no-docker --verbose

      - name: Publish documentation
        if: ${{ github.event_name == 'push' }}
        env:
          TECHDOCS_S3_BUCKET: ${{ secrets.TECHDOCS_S3_BUCKET }}
          AWS_ACCESS_KEY_ID: ${{ secrets.AWS_ACCESS_KEY_ID }}
          AWS_SECRET_ACCESS_KEY: ${{ secrets.AWS_SECRET_ACCESS_KEY }}
          AWS_REGION: ${{ secrets.AWS_REGION }}
        run: |
          techdocs-cli publish \
            --publisher-type awsS3 \
            --storage-name "$TECHDOCS_S3_BUCKET" \
            --entity default/Component/payment-api \
            --directory ./site \
            --skip-if-unchanged
```

This is an illustrative template; pin Node/Python/CLI versions matching the toolchain tested in your organization. For monorepos, pass `--source-dir` to the exact component directory and configure the right entity path. Do not expose publish credentials to jobs running for pull requests from forks or untrusted branches.

The template above illustrates supplying credentials via CI secrets to make the publish flow clear. For production GitHub Actions, prefer OIDC/workload identity to exchange workflow identity for short-lived credentials via an IAM role; restrict the trust policy by approved repository, branch, or environment. For other CI providers, use secret managers and short-lived tokens per platform capabilities, avoiding long-lived access keys.

### 6.5. Separating build permissions and publish permissions

The CI/CD publisher needs write access to the TechDocs prefix/bucket; `techdocs-backend` only needs read access. When using shared storage:

- Scope CI credentials to the target publish bucket/prefix.
- Restrict delete permissions if the pipeline only needs to upload/update.
- Do not let the frontend access private buckets directly.
- Keep `techdocs-backend` as the read point via Backstage's authentication mechanism.
- Rotate credentials and avoid printing tokens in logs.

## 7. Managing documentation quality and freshness

### 7.1. What can CI verify?

CI can confirm:

- MkDocs parses mkdocs.yml.
- Pages listed in nav exist.
- Markdown and assets build.
- Required plugins/extensions are installed.
- Internal links can be checked using link checker tools.
- TechDocs CLI generates valid output.
- Publish completes under the exact entity triplet.

CI cannot prove every instruction matches real-world behavior. For instance, a deployment command can still build cleanly even if a flag is obsolete or a runbook names the wrong dashboard. These require technical reviewers and hands-on verification.

### 7.2. Defining review cadence

Suggested review schedule by rate of change:

| Documentation type | Suggested cadence | Event triggering early review |
| --- | --- | --- |
| API contracts and integration guides | Every API change; review per release | Breaking change, schema change |
| Deployment and configuration | Every pipeline/manifest/config change | Cluster, secret, network, or runtime change |
| Runbooks and incident response | After every related incident; quarterly review | Alert, SLO, dependency, or on-call change |
| Architecture and dependencies | When topology changes; semi-annual review | Adding/removing services, databases, queues, or trust boundaries |
| Onboarding/development guides | Semi-annual review | Toolchain, build/test command, or local setup change |

The cadence above is an organizational reference policy, not an automatic scheduling feature provided by TechDocs.

### 7.3. Recording review dates and documentation status

You can add metadata at the top of pages or a `docs/maintenance.md` page:

```markdown
## Documentation maintenance

- Content owner: Payments Platform
- Reviewers: Payments Platform, SRE
- Last reviewed: 2026-11-15
- Review cadence: quarterly
- Source revision: updated per repository commit
```

This information is a team-maintained content convention. TechDocs does not automatically verify whether Last reviewed is accurate. If an organization wants automated freshness dashboards, it must build its own automation/metadata convention and cross-check against Git history or the Catalog.

### 7.4. Avoiding stale documentation

Signs to check for:

- CLI commands that no longer exist or whose flags changed.
- UI screenshots that no longer resemble the current system.
- Changed dashboard URLs, service endpoints, or owner groups.
- Configuration examples containing unsafe mock secrets or old environment names.
- Runbooks referencing deleted alerts, metrics, or clusters.
- API docs no longer matching published schemas.

For critical runbooks, practice them on schedule or during game days. A page that builds cleanly yet nobody can follow remains low-quality documentation.

### 7.5. Tying documentation to software versions

Under docs-like-code, building TechDocs from the same commit/tag as code lets readers trace content back to the released revision. Pipelines should retain commit SHA, release tag, or build ID in CI metadata/artifacts for auditability.

A standard TechDocs site for an entity reflects that entity's latest publish. If your organization needs users to read docs for multiple older releases, design an explicit versioning strategy, such as:

- Maintaining versioned documentation in the repository with navigation linking to each release.
- Creating separate entities/sites for long-term versioned docs.
- Using a documentation versioning system compatible with the engine and tested with TechDocs.

Do not assume simply creating a Git tag makes Backstage automatically display a documentation version selector. Verify how publishing, storage paths, and links between releases behave before announcing a versioned docs process.

## 8. Documentation lifecycle when services change or retire

### 8.1. Major changes and breaking changes

When a service's API or behavior changes incompatibly:

1. State clearly which version/commit the change applies to.
2. Update the API reference and migration guide.
3. State support timelines for older versions if any.
4. Update integration examples and runbooks.
5. Add links from older docs to the new guide.
6. Publish TechDocs after the change merges/releases.

Do not silently overwrite an older guide if users still need it to operate a running version. Distinguish instructions for the current release from migration guides.

### 8.2. Deprecated and retired

When a Component moves to deprecated:

- Update spec.lifecycle in the Catalog.
- Add a notice on the TechDocs page with deprecation date and end-of-support milestone.
- Name the replacement service and migration path.
- Keep needed runbooks while old versions remain operating.
- Transfer spec.owner if responsibilities were handed over.

When a service is retired:

- Confirm no consumers or workloads still need the documentation.
- Archive documentation per audit/retention policy.
- Remove links or entities from active experiences when appropriate.
- Keep a brief tombstone page stating retired status, end date, and replacement service if users might still search for it.

Do not immediately delete repositories or docs buckets upon removing a Component from the Catalog if the organization still has retention obligations or needs historical incident investigation.

### 8.3. Shared documentation in a monorepo

When a single TechDocs site serves multiple Components:

- Choose one entity as the site owner and assign spec.owner to that entity.
- Use backstage.io/techdocs-entity so other Components reference the shared site.
- Use backstage.io/techdocs-entity-path when needing to open a Component's exact documentation section.
- Define content section owners in CODEOWNERS or review processes.
- Trigger builds whenever any part of the shared site's source changes.

A shared site reduces build counts and avoids content duplication, but requires clear approval rules because a single pull request can affect multiple Components.

## 9. Security and documentation source controls

TechDocs builds static sites from content and MkDocs plugins. Therefore:

- Do not place tokens, private keys, passwords, connection strings, or sensitive production data in Markdown, examples, or screenshots.
- Use mock secrets and anonymized data in examples.
- Check attachments, images, and output logs before publishing.
- Only allow CI/CD to write to the required storage prefix; techdocs-backend uses read permissions.
- Do not open public buckets if documentation contains internal information.
- Review MkDocs plugins/extensions before allowing them in builds.

TechDocs checks a list of permitted plugins and Markdown extensions. Custom plugins can run code or make outbound requests during build; only expand the allowlist after auditing the plugin and its configuration. Do not add unfamiliar plugins just to quick-fix a rendering issue.

TechDocs read access and source repository read access are also two separate scopes. If documentation contains sensitive information, design appropriate access controls across Backstage/storage and repositories; do not treat spec.owner as an ACL.

## 10. Troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| TechDocs page missing on Component | Missing or wrong backstage.io/techdocs-ref | Check annotation and location reference |
| Build reports mkdocs.yml not found | File not in directory pointed to by techdocs-ref | Fix source directory or annotation |
| Build reports docs/index.md missing | Entry point missing or wrong docs_dir | Create index.md or configure right docs_dir |
| Navigation points to missing page | nav not updated after renaming file | Fix mkdocs.yml and re-verify links |
| Image fails to display | Asset path casing mismatch or outside source tree | Use relative path and commit asset |
| CI build succeeds yet Backstage shows old site | Published under wrong entity triplet, branch, or storage prefix | Compare namespace/kind/name, commit, and publisher config |
| CI publish gets AccessDenied | Credentials lack write permission or wrong bucket | Check IAM and bucket/prefix |
| Backstage cannot read site from storage | Backend lacks read permission or publisher config differs from CI | Check read permissions and techdocs.publisher config |
| Local build passes yet CI fails | Different MkDocs/plugin or dependency versions | Pin toolchain and build with same image/CLI |
| MkDocs plugin ignored | Plugin not on TechDocs allowlist | Check logs and audit plugin before permitting |
| Docs not updated when source code changes | CI triggers only on docs/** | Expand path triggers or run build on every PR |
| Component points to another entity's docs | Confused techdocs-entity with spec.owner | Check site-owning entity and accountable owner |
| Owner no longer exists | Group renamed/deleted without updating Catalog metadata | Transfer spec.owner to a valid Group |

When builds fail, preview from the repository root:

```bash
npx @techdocs/cli serve
```

This command tests MkDocs and TechDocs pages in a Backstage-like environment before investigating publisher/storage.

## 11. Sample operational workflow for DEVOPS_BACKSTAGE

Suppose payments-platform owns payment-api and the SRE team reviews runbooks. Update workflow per release:

1. Developer changes an API or configuration and flags affected docs in the pull request.
2. Developer updates corresponding API/configuration pages alongside code.
3. CI runs link checks, TechDocs generate, and Catalog descriptor validation.
4. CODEOWNERS requests payments-platform to review service content and SRE to review docs/operations/.
5. When merged to main, the pipeline publishes the site for entity default/Component/payment-api.
6. TechDocs backend reads the site from the private bucket and serves content to TechDocs Reader.
7. Owner opens the Component page in Backstage, verifies new content, and confirms the published revision.
8. After release, the team reviews runbooks during operational reviews; if alerts or dependencies change, open a PR to update immediately.

In a monorepo containing multiple services, the entity owning the shared documentation set might be component:default/platform-handbook. Other Components reference it via backstage.io/techdocs-entity, while using techdocs-entity-path to open their exact documentation section.

## 12. Hands-on exercise

An organization has three Components: payment-api, payment-worker, and billing-web. All three belong to System payment-platform; payment-api and payment-worker live in a monorepo, while billing-web has its own repository.

Perform the following:

1. Choose an owner Group for each Component and explain the owner's responsibilities.
2. Design the docs structure and mkdocs.yml for the monorepo.
3. Declare backstage.io/techdocs-ref for the entity owning the site.
4. Use backstage.io/techdocs-entity and backstage.io/techdocs-entity-path so payment-worker references shared documentation.
5. Design CODEOWNERS for API, deployment, and runbooks.
6. Write a pull request checklist for changing an API endpoint, secret, or Kubernetes manifest.
7. Build CI running TechDocs build on pull requests and publishing after merge.
8. Propose a review cadence and how to flag stale documentation.
9. Describe how to archive old documentation when payment-worker is retired.

**Completion criteria:** Catalog identifies accountable teams; each entity points to the right site/source; code changes include documentation evaluation; CI builds/publishes the right entity; appropriate reviewers approve; legacy docs have review, versioning, and retirement processes.

## Official references

- [Backstage – TechDocs Overview](https://backstage.io/docs/features/techdocs/)
- [Backstage – Creating and Publishing Documentation](https://backstage.io/docs/features/techdocs/creating-and-publishing/)
- [Backstage – TechDocs Architecture](https://backstage.io/docs/features/techdocs/architecture/)
- [Backstage – Configuring CI/CD to Generate and Publish TechDocs](https://backstage.io/docs/features/techdocs/configuring-ci-cd/)
- [Backstage – TechDocs Configuration Options](https://backstage.io/docs/features/techdocs/configuration/)
- [Backstage – TechDocs CLI](https://backstage.io/docs/features/techdocs/cli/)
- [Backstage – Troubleshooting TechDocs](https://backstage.io/docs/features/techdocs/troubleshooting/)
- [Backstage – Well-known Catalog Annotations](https://backstage.io/docs/features/software-catalog/well-known-annotations/)
- [Backstage – Catalog Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/)
