# Deploying to Staging and Verifying Critical Flows

## Learning Objectives

After this lesson, you will be able to:

1. Design a pipeline taking a Backstage release from pull request to a testable staging environment.
2. Produce artifacts with immutable identifiers and deploy the exact verified artifact.
3. Prepare staging-specific configurations, secrets, databases, and identities.
4. Deploy Backstage via rolling updates and verify readiness/liveness.
5. Verify Software Catalog, authentication/permissions, Software Templates, TechDocs, and CI/CD integration flows.
6. Read logs, metrics, and traces and triage post-deployment errors.
7. Decide to promote or roll back based on clear criteria.

> **DEVOPS_BACKSTAGE Context:** The developer portal combines Software Catalog, ownership metadata, Software Templates, and TechDocs into a self-service experience, while integrating DevOps tools, identity management, and safe deployments. A portal upgrade can affect login, entity ingestion, repository creation, documentation, and pipeline status. Staging must therefore verify these flows using test accounts and resources before promoting a release to production.

## 1. Role of Staging in the Release Lifecycle

Staging is a pre-production environment used to confirm that an artifact, configuration, and integration set operate together cleanly. It should closely resemble production in architecture, dependency versions, network policies, authentication, database engine, and deployment mechanics. Data and credentials must be isolated.

A good staging deployment answers four questions:

- Was the artifact built from the exact commit and can its origin be traced?
- Does the backend boot, connect to the database, authenticate, and serve traffic?
- Do critical user flows run end-to-end across the frontend, backend plugins, and external systems?
- When checks fail, can operators halt the rollout or revert to the prior version?

Staging is not the place to re-run the entire unit test suite. Unit tests and static checks run earlier in CI; staging focuses on integrated behavior of the packaged artifact in a production-like environment.

### 1.1. Release Flow

```mermaid
flowchart TD
    PR[Pull request] --> CI[Lint, typecheck, tests, config validation]
    CI --> BUILD[Build backend and frontend]
    BUILD --> IMAGE[Build and scan container image]
    IMAGE --> REG[Push immutable image to registry]
    REG --> PRE[Prepare staging config, secrets and database]
    PRE --> DEPLOY[Deploy staging]
    DEPLOY --> HEALTH[Readiness and liveness]
    HEALTH --> SMOKE[Smoke tests]
    SMOKE --> E2E[Critical flow tests]
    E2E --> OBS[Observe metrics, logs and traces]
    OBS --> GATE{Release gate passes?}
    GATE -->|Yes| PROMOTE[Promote same image digest]
    GATE -->|No| ROLLBACK[Rollback or stop rollout]
    PROMOTE --> PROD[Production rollout]
```

A key principle is to build once and promote the same artifact. Never rebuild a separate image for production from the same source commit because the outcome may differ due to dependencies, build environment, or package download timing.

### 1.2. Distinguishing Three Verification Layers

| Layer | Purpose | Examples |
| --- | --- | --- |
| CI checks | Catch code and config errors early | Lint, TypeScript, unit tests, config checks |
| Deployment health | Confirm processes and backend are ready for traffic | Startup, readiness/liveness, database connection |
| Business smoke/E2E | Confirm users can complete critical workflows | Sign in, open entity, scaffold test service, read TechDocs, view CI status |

A health endpoint returning 200 does not prove Catalog ingestion, OAuth callbacks, or Scaffolder publish actions work. Each business flow must be verified once the deployment is ready.

## 2. Preparing the Staging Environment

### 2.1. Resource Isolation

Staging should have:

- Dedicated namespace, deployment, and service.
- Dedicated PostgreSQL database or cluster; never share the production database.
- Dedicated object storage bucket/prefix for TechDocs and artifacts.
- Dedicated OAuth client, callback URL, and test identities.
- Sandbox SCM organization/repository or test project.
- CI/CD credentials scoped only to reading status or running test pipelines.
- Dedicated secret store paths and service accounts.
- Dedicated DNS/ingress, e.g., `backstage-staging.company.example`.

Never copy production credentials verbatim to staging. If near-realistic data is needed, use sanitized datasets or team-owned fixtures.

### 2.2. Intentional Parity Checks

Staging does not need production capacity, but needs parity in factors affecting behavior:

- Same Backstage release and lockfile.
- Same Node.js runtime and OS/container base image.
- Same database engine and migration strategy.
- Same auth provider class, sign-in resolver, and permission policy.
- Same plugin set, integrations, and TechDocs builder/publisher mode.
- Same ingress, TLS termination, proxy headers, and service-to-service auth pattern.
- Resource limits sufficient to surface startup, memory, or concurrency bugs.

Document every difference that could impact results. For example, if staging uses a smaller bucket or a CI provider sandbox, reflect that in the test plan.

### 2.3. Preparing Configurations and Secrets

Separate non-sensitive configuration from secrets:

- `app-config.yaml` and `app-config.staging.yaml` hold URLs, plugin settings, auth environment, database client, and TechDocs publisher.
- Secret store supplies database passwords, OAuth client secrets, SCM tokens, cloud credentials, and signing keys.
- Never write secrets into repositories, Docker images, ConfigMaps, or pipeline logs.
- Verify required environment variables exist before rollout.
- Restrict secret read access to the exact workload identity.

Illustrative staging config example:

```yaml
app:
  baseUrl: https://backstage-staging.company.example

backend:
  baseUrl: https://backstage-staging.company.example
  database:
    client: pg
    connection:
      host: ${STAGING_DB_HOST}
      port: 5432
      database: backstage_staging
      user: ${STAGING_DB_USER}
      password: ${STAGING_DB_PASSWORD}
      ssl:
        ca:
          $file: /etc/backstage/certs/staging-postgres-ca.pem

auth:
  environment: staging

techdocs:
  builder: external
  publisher:
    type: awsS3
    bucketName: backstage-staging-techdocs
```

This configuration is illustrative. Auth provider structures, database connections, TechDocs publishers, and secret references must match your active Backstage release and infrastructure. If the auth provider requires separate callback URLs, register the exact staging URL with the identity provider.

### 2.4. Database and Migrations

Before deploying:

1. Confirm the staging database exists and the backend identity holds needed permissions.
2. Confirm the latest backup/snapshot and known restore procedure.
3. Verify new migrations are compatible with the current backend version.
4. Prefer expand-contract migrations: add compatible columns/tables first, shift the app, then drop old schemas in a later release.
5. Do not run migrations concurrently across multiple backend replicas manually if plugins lack coordination mechanisms.
6. Measure migration duration and locks on staging with representative data.
7. Confirm application rollback can still run against the post-migration schema.

Rolling back a container image does not automatically roll back database schemas. Destructive migrations or column renames can prevent the old version from booting; maintain a separate data recovery plan.

## 3. CI Gates Before Deploying to Staging

A Backstage pipeline should verify code, configuration, and artifacts prior to deployment.

### 3.1. Static Checks and Tests

Common commands in a Backstage monorepo:

```bash
yarn backstage-cli repo lint
yarn tsc:full
yarn backstage-cli repo test
yarn backstage-cli repo list-deprecations
yarn backstage-cli config:check --lax --strict \
  --config app-config.yaml \
  --config app-config.staging.yaml
yarn build:all
yarn build-image
```

Explanation:

- `repo lint` checks style, unused imports, and lint errors across packages.
- `tsc:full` runs full type-checking without relying on incremental builds.
- `repo test` runs the monorepo test suite.
- `repo list-deprecations` detects deprecated APIs.
- `config:check` validates config structure against schemas; `--lax` allows unresolved environment variables in CI while `--strict` still enforces the schema.
- `build:all` generates bundles needed for backend/frontend.
- `build-image` verifies the Docker image can be packaged.

Script names may differ by template repository and Backstage version. Check actual scripts in the application's `package.json`.

### 3.2. Environment-Specific Configuration Checks

Do not put real secrets into config validation steps. Use placeholders or unresolved variables in lax mode, then verify secret presence via the secret manager at deployment.

Include dedicated checks for:

- Frontend/backend `baseUrl`.
- Auth environment and callback URLs.
- Database client, host, database name, and TLS mode.
- Plugin integrations and SCM host allowlists.
- TechDocs builder, publisher, and bucket.
- Permission policy and default auth policy.
- Required plugins included in the backend bundle.

### 3.3. Artifacts, Provenance, and Security Scans

After building:

- Attach commit SHA to image tags for source traceability.
- Record the image digest from the registry.
- Generate an SBOM if required by the organization.
- Scan the image and dependencies per policy.
- Do not rely on mutable tags like `latest` as the sole promotion identifier.
- Store build logs, test reports, and scan reports alongside release metadata.
- Deploy only artifacts that passed gates.

Example convention:

```text
Image tag: registry.company.example/devops-backstage:<commit-sha>
Image digest: registry.company.example/devops-backstage@sha256:<digest>

Release record:
  commit: <commit-sha>
  imageDigest: sha256:<digest>
  ciRun: <pipeline-run-id>
  testReport: <artifact-reference>
  scanReport: <artifact-reference>
```

Never place secrets in image labels, build arguments, or release metadata.

## 4. Deploying to Staging

### 4.1. Deploying a Digest-Pinned Image

Kubernetes Deployments should reference the built and scanned image digest. Container section example:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: backstage
  namespace: backstage-staging
spec:
  replicas: 2
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app: backstage
  template:
    metadata:
      labels:
        app: backstage
    spec:
      containers:
        - name: backstage
          image: registry.company.example/devops-backstage@sha256:REPLACE_WITH_DIGEST
          ports:
            - name: backend
              containerPort: 7007
          envFrom:
            - secretRef:
                name: backstage-staging-secrets
          readinessProbe:
            httpGet:
              path: /.backstage/health/v1/readiness
              port: backend
            initialDelaySeconds: 10
            periodSeconds: 10
            timeoutSeconds: 3
            failureThreshold: 6
          livenessProbe:
            httpGet:
              path: /.backstage/health/v1/liveness
              port: backend
            initialDelaySeconds: 30
            periodSeconds: 20
            timeoutSeconds: 3
            failureThreshold: 3
```

Adjust the manifest for your cluster's ports, securityContext, resources, service accounts, ingress, and deployment conventions. Do not treat this example as a complete production manifest.

### 4.2. Readiness and Liveness

The Backstage New Backend provides:

- `/.backstage/health/v1/readiness`: indicates the backend is ready to serve traffic.
- `/.backstage/health/v1/liveness`: indicates the backend process is alive.

When readiness fails, the orchestrator stops routing traffic to the pod. Repeated liveness failures can cause the pod to be restarted.

Do not configure liveness to depend on every external system such as SCM, CI providers, or object storage. A transient provider outage should not trigger a restart loop across the entire backend. Decide whether readiness should depend on the database or essential services based on health service semantics and application requirements.

### 4.3. Monitoring the Rollout

Common Kubernetes commands:

```bash
kubectl -n backstage-staging rollout status deployment/backstage
kubectl -n backstage-staging get pods -o wide
kubectl -n backstage-staging describe deployment backstage
kubectl -n backstage-staging logs deployment/backstage --since=15m
```

If the rollout does not complete:

1. Check if pods are `Pending`, `ImagePullBackOff`, `CrashLoopBackOff`, or failing readiness.
2. Inspect namespace events and container logs.
3. Verify the image digest, pull permissions, and architecture.
4. Check secret mounts, configuration, database connectivity, and auth setup.
5. Inspect migration errors before scaling replicas or repeatedly restarting.
6. Halt the rollout if there are signs of data errors or side effects.

### 4.4. Checking Health Over HTTP

From a machine or runner with network access to staging:

```bash
curl --fail --silent --show-error \
  https://backstage-staging.company.example/.backstage/health/v1/readiness

curl --fail --silent --show-error \
  https://backstage-staging.company.example/.backstage/health/v1/liveness
```

If endpoints are internal-only, run `curl` from a pod or via port-forwarding. Do not expose health endpoints to the public Internet wider than necessary; apply appropriate ingress/network policies.

## 5. Post-Deployment Smoke Tests

Smoke tests are a small, fast set of checks confirming core functionality still works after rollout. Run them after readiness succeeds and before opening access to a broader testing group.

### 5.1. Checking Frontend and Backend

- Open the staging URL through ingress and confirm the TLS certificate is valid.
- Load the home page, static assets, and primary plugin routes.
- Confirm the frontend calls the staging backend base URL, never production.
- Inspect browser console and network tab for JS errors, CORS issues, or unexpected 401/403s.
- Hit backend health endpoints and confirm responses originate from the expected service.

Do not rely solely on the home page returning 200; a frontend bundle can load while underlying plugin APIs fail.

### 5.2. Checking the Software Catalog

Select a pre-known set of staging entities such as Component, API, Resource, and Group:

1. Open the Catalog and search for entities by name.
2. Open entity details and verify metadata, owner, lifecycle, system, and relations.
3. Open API/Dependencies tabs or entity-attached plugin tabs if present.
4. Check entity source/location and refresh timestamps.
5. Edit a fixture metadata file in a sandbox repository, wait for provider/refresh processing, and confirm the Catalog reflects the update.
6. Inspect entity processing errors and backend logs if entities fail to appear.

The Catalog is an eventually consistent system. Source changes do not necessarily appear instantaneously; tests must allow reasonable timeouts and distinguish ingestion delay from processing errors.

### 5.3. Checking Authentication and Permissions

Use at least two test identities representing two roles:

- Standard developer.
- Platform maintainer or operator.

Verify:

- Signing in through the staging identity provider.
- User identity resolves to the expected Backstage user entity.
- Group memberships and ownership sync as expected.
- Developers can access permitted pages and actions.
- Developers are denied when attempting operator-only actions.
- Operators can perform authorized administrative actions.
- APIs return 401 when unauthenticated and 403 when authenticated without sufficient permissions, if configured by policy.
- Sign-out/session expiration works and does not retain production sessions.

Do not merely verify UI buttons are hidden. Call the corresponding API or action with an under-privileged identity to confirm backend policy actually blocks it.

### 5.4. Checking Software Templates and Scaffolder

Select a test template creating a service repository in the SCM sandbox:

1. Open the Create page and confirm the expected template appears.
2. Open the form and check required fields, enums, defaults, and validation.
3. Proceed to the review page and confirm key inputs render properly.
4. Execute the template using a unique staging repository name.
5. Monitor the task to a terminal state and inspect step logs.
6. Confirm the repository is created in the right SCM organization/project.
7. Check skeleton files, `catalog-info.yaml`, CI workflows, and docs files.
8. Confirm the Catalog ingests the new entity with the right owner and metadata.
9. Confirm actions did not create repositories outside the sandbox or use production credentials.

If templates invoke cloud APIs or deployment actions, use a test project/namespace with bounded quotas. Never use Start Over to retry side-effecting operations before determining whether the prior task created resources.

### 5.5. Checking TechDocs

For an entity with published documentation:

- Open the Docs tab from the entity page.
- Confirm the TechDocs page loads and navigation works.
- Open at least one subpage and one asset (image or diagram).
- Verify the latest version/content published from CI appears.
- Confirm staging uses the right bucket or storage prefix.
- If using an external builder, confirm CI ran generate and publish; the backend only reads the generated site.
- Check publisher logs and object storage if docs return 404.

Example of two commands in a CI job using TechDocs CLI and the S3 publisher:

```bash
npx @techdocs/cli generate --no-docker --source-dir ./repo --output-dir ./site
npx @techdocs/cli publish \
  --publisher-type awsS3 \
  --storage-name "$TECHDOCS_S3_BUCKET_NAME" \
  --entity default/component/payments \
  --directory ./site
```

The CI job needs write access to the staging bucket and must specify the entity reference matching the entity in the Catalog. Never use production buckets or cloud credentials in staging jobs.

If using the TechDocs local builder in staging, explicitly document this difference if production uses the external builder. For recommended production deployments, building and publishing docs from CI decouples generation work from backend requests.

### 5.6. Checking CI/CD Integrations

Select a sandbox repository connected to a CI provider:

1. Open the entity page and locate the corresponding CI/CD card/tab.
2. Verify the repository URL and project mapping are accurate.
3. Trigger a safe pipeline or inspect a completed fixture pipeline run.
4. Confirm Backstage displays run status, branch, commit, and timestamp.
5. Open run details if supported by the plugin and confirm links point to the staging CI system.
6. Test webhook or polling status updates after the pipeline runs.
7. Test an expired or under-privileged credential in a test setup to confirm errors surface clearly.
8. Confirm tokens/secrets never appear in the UI, logs, or task outputs.

Route names, cards, and status fields depend on the installed CI/CD plugin. Identify the plugin owner and expected behavior in the test plan beforehand.

### 5.7. Smoke Test Matrix

| Flow | Action | Expected Outcome | Evidence |
| --- | --- | --- | --- |
| Frontend/backend | Open staging and hit health | UI loads, API responds | HTTP results, browser console |
| Catalog | Search fixture entity | Entity and metadata accurate | Entity ref, owner, relations |
| Ingestion | Update catalog-info fixture | Catalog updates within timeout | Entity refresh time, logs |
| Authentication | Sign in as test user | Identity resolves properly | User entity, session |
| Permission | Call forbidden action | Backend denies request | 403/policy audit |
| Scaffolder | Run sandbox template | Task completes and repo created properly | Task ID, repository URL |
| TechDocs | Open entity docs | Pages and assets load | Entity ref, page URL |
| CI/CD | View pipeline run | Status/commit match | Run ID, plugin view |
| Observability | Find trace/log by task | Correlation and clear errors present | Trace ID, structured logs |

Each test should record the timestamp, commit SHA, image digest, test identity, entity ref, task ID, or corresponding CI run ID. This lets you trace any failure back to the tested release.

## 6. End-to-End Verification for the Service Creation Flow

A high-value E2E flow runs from form submission to repository, Catalog, TechDocs, and CI:

```mermaid
sequenceDiagram
    actor Dev as Developer
    participant UI as Backstage UI
    participant SF as Scaffolder
    participant SCM as SCM Sandbox
    participant CAT as Software Catalog
    participant CI as CI Provider
    participant TD as TechDocs Storage
    Dev->>UI: Sign in and open Create
    UI->>SF: Submit template parameters
    SF->>SCM: Create repository and files
    SCM-->>SF: Repository URL and commit
    SF-->>UI: Task completed and outputs
    SCM->>CAT: Publish catalog-info.yaml
    CAT-->>UI: Entity appears in Catalog
    SCM->>CI: Trigger pipeline
    CI->>TD: Generate and publish docs
    UI->>TD: Open entity TechDocs page
    TD-->>UI: Render published documentation
```

This flow tests how integrations connect together rather than testing individual plugins in isolation.

### 6.1. E2E Pass Criteria

- Scaffolder task completes with no unexpected skipped steps.
- Repository is created in the right organization, project, and visibility.
- Default branch contains a valid `catalog-info.yaml`.
- Entity appears with the expected namespace, owner, and lifecycle.
- CI pipeline is triggered by the new commit and succeeds.
- TechDocs site is generated/published and opens from the entity page.
- Returned URLs all point to staging/sandbox.
- No secrets appear in files, commits, task outputs, or logs.

### 6.2. Post-E2E Cleanup

Maintain a list of test resources for controlled cleanup:

- Sandbox repositories created for the test run.
- Cloud resources or deployments in the test namespace.
- Catalog fixture entities if fixture sources are managed separately.
- Task logs/artifacts per retention policy.
- TechDocs objects/prefixes only when no longer used by other tests or teams.

Never delete resources solely by approximate name matching. Use task IDs, commit SHAs, resource IDs, or test-run-specific labels to target exact test-created objects.

## 7. Checking Critical APIs, Plugins, and Integrations

Beyond primary user flows, pick a representative API/endpoint for each critical plugin:

- Catalog API returns fixture entities and filters accurately.
- Scaffolder API lists tasks and returns status for test tasks.
- Permission API/policies evaluate consistently with identity.
- Search returns results for newly ingested entities.
- CI/CD plugin returns data from the configured provider.
- Kubernetes plugin shows permitted clusters/resources if installed.
- API plugin displays OpenAPI metadata for fixture API entities.
- Custom backend plugins respond properly and enforce auth/service-to-service policies.

There is no need to hit every endpoint of every plugin on every deployment. Choose critical paths based on usage, blast radius, and impact of failure. Less frequently used plugins can be verified on a schedule or per release.

### 7.1. Checking SCM Integration

Verify:

- Hosts are selected from staging integration config.
- Repository URLs parse provider/organization/project accurately.
- Tokens hold minimal scopes needed for tested operations.
- Publish actions create repositories or pull requests in the right target.
- Catalog locations read `catalog-info.yaml` from repositories.
- Links on entity pages open the right repository and branch.

### 7.2. Checking CI Webhooks and Polling

If the provider pushes webhooks:

- Verify staging webhook URL, signing secret, and event subscriptions.
- Verify signature validation and replay protection if supported by the plugin.
- Test event delivery, retries, and duplicate events.
- Confirm stale statuses update when new events arrive.

If the plugin polls:

- Verify schedule, API rate limits, and token permissions.
- Confirm statuses update after a polling cycle.
- Confirm provider errors do not cause backend restarts or unbounded queue backlogs.

### 7.3. Checking Callbacks and External URLs

Some integrations use callbacks, redirects, or webhooks. Check:

- External callback URLs are registered with the staging hostname.
- Reverse proxies forward expected `X-Forwarded-*` headers.
- Cookies carry appropriate `Secure`/`SameSite` attributes.
- Redirects never route back to production.
- CORS permits only required origins.
- Staging webhook secrets differ from production.

## 8. Post-Deployment Observability

Smoke tests validate functionality at a single point in time. Observability confirms the system remains stable as traffic, ingestion, and scheduled tasks scale.

### 8.1. Metrics

Backstage supports OpenTelemetry on the backend. Example metrics to monitor:

| Metric | Meaning | Signs to Investigate |
| --- | --- | --- |
| catalog_entities_count | Total entities in Catalog | Sudden drop after deploy |
| catalog.processed.entities.count | Number of processed entities | Backlog or stalled ingestion |
| catalog.processing.duration | Entity processing time | Sustained increase |
| scaffolder.task.count | Count of Scaffolder tasks | Spike in failures or abnormal volume |
| scaffolder.task.duration | Task execution time | Sharp rise or timeouts |

Exact metric names may vary by plugin and version. Inspect actual deployment metrics before writing alert rules; never assume every plugin emits all metrics above.

Beyond Backstage metrics, monitor:

- HTTP request rates, latency, and error rates.
- Node.js CPU, memory, event loop delay, and process restarts.
- PostgreSQL connections, query latency, locks, and pool acquire timeouts.
- SCM/CI provider API latency, rate limits, and errors.
- TechDocs publish failures and object storage errors.
- Kubernetes pod readiness, restarts, and rollout status.

### 8.2. Structured Logs and Traces

The Backstage backend emits structured JSON logs to stdout by default with fields such as `service`, `plugin`, `level`, and `message`. Collect logs by pod, release, namespace, and timestamp.

With OpenTelemetry tracing:

- Attach trace/correlation IDs to test runs and tasks.
- Inspect traces for sign-in requests, Catalog queries, or Scaffolder tasks if instrumentation supports them.
- Correlate error spans with backend plugins, databases, or external providers.
- Never record tokens, authorization headers, secrets, or sensitive form inputs in span attributes.

### 8.3. Distinguishing Application Errors from Dependency Errors

| Symptom | First Place to Check |
| --- | --- |
| Backend fails readiness | Startup logs, config, database, plugin init |
| UI loads but API returns 401 | Session, auth base URL, cookies, proxy |
| API returns 403 | Permission policy, user/group identity, resource conditions |
| Catalog missing entities | Provider schedules, source URLs, processing errors |
| Scaffolder task fails | Action step logs, SCM credentials, permissions, external APIs |
| TechDocs 404 | Entity docs annotations, CI generate/publish, bucket/prefix |
| CI status stale | Webhook delivery, polling schedule, provider API/rate limits |
| Latency rises after deploy | Database queries, plugin init, external calls, resource limits |

Do not blindly raise timeouts or keep restarting pods before isolating the failing layer. Preserve the release digest, trace ID, task ID, and timestamps for reproduction.

## 9. Release Gate: Staging Promotion Criteria

Define gates before starting tests. Example:

| Gate | Pass Condition |
| --- | --- |
| Artifact | Image digest matches release record and security scan meets policy |
| Deployment | Rollout completes, pods stable, readiness/liveness healthy |
| Database | Migrations complete, no abnormal locks/errors |
| Authentication | Test identities sign in and resolve properly |
| Permission | Both allowed and denied flows match expectations |
| Catalog | Fixture entities exist with accurate metadata/relations |
| Scaffolder | Sandbox template completes and creates expected repository |
| TechDocs | Site and assets readable from staging storage |
| CI/CD | Pipeline run or webhook/polling updates status accurately |
| Observability | No regressions exceeding defined thresholds |
| Security | No leaked secrets, no unintended calls to production endpoints |
| Operations | Rollback owner, previous image, and schema recovery plan ready |

Latency thresholds, error rates, Catalog ingestion wait times, and Scaffolder completion budgets must be derived from your organization's SLOs or baselines. Never apply a single universal number across all Backstage installations.

### 9.1. Rules to Halt Rollout

Halt the rollout and do not promote if:

- Readiness is unstable or pods restart repeatedly.
- Database migrations fail or break compatibility with the prior version.
- Users sign in under wrong identities or permissions widen unexpectedly.
- Templates create resources in wrong projects/organizations or use production credentials.
- Catalog loses critical entities or ingestion errors spike abnormally.
- TechDocs/CI integrations fail on critical paths.
- Secrets appear in logs, task outputs, repositories, or artifacts.
- Signs of data corruption, duplicate side effects, or security regressions emerge.

Never mark a release as passing just because most tests are green if any security- or data-impacting flow fails.

## 10. Rollback and Recovery

### 10.1. Application Rollback

When the release gate fails:

1. Halt promotion and notify the release owner.
2. Record the image digest, deployment revision, task IDs, and observed errors.
3. Determine whether the bug is application-only or already altered data/schemas.
4. If schemas remain backward compatible, redeploy the prior image digest.
5. Monitor readiness, error rates, and affected smoke tests.
6. Confirm Scaffolder or CI pipeline side effects will not duplicate on retry.
7. Open an incident/change record and retain logs for analysis.

Kubernetes example to undo a deployment revision:

```bash
kubectl -n backstage-staging rollout history deployment/backstage
kubectl -n backstage-staging rollout undo deployment/backstage
kubectl -n backstage-staging rollout status deployment/backstage
```

In standard pipelines, rolling back by re-pinning a known-good image digest is usually safer to control than relying on revision numbers. Use the method fitting your organization's release tooling.

### 10.2. Database Migrations and Rollback

Application rollback does not equate to database rollback. For migrations:

- Prefer migrations backward compatible across at least one release.
- Never drop columns or alter data types until all application versions stop referencing the old schema.
- If a migration introduces destructive changes, have backups and restore rehearsals in place.
- Run down migrations only after evaluating data loss and compatibility.
- If the schema cannot be rolled back safely, keep the new schema and ship a compatible hotfix.

### 10.3. Side Effects Outside Backstage

A template or pipeline may have created repositories, pull requests, cloud resources, or deployments before a task fails. Before retrying or rolling back:

- Check task outputs and external resource IDs.
- Check whether the provider supports idempotency keys or operation history.
- Determine whether resources were partially created or finalized.
- Execute reviewed cleanup/compensation actions.
- Never automatically delete production resources merely because a staging task failed.

## 11. Promoting the Same Artifact to Production

After staging passes:

1. Freeze the release record containing commit SHA, image digest, scan reports, and test evidence.
2. Promote the exact image digest verified on staging.
3. Load production config and secrets from the production secret manager.
4. Confirm the production database, auth provider, callback URLs, and TechDocs storage are provisioned.
5. Verify migration compatibility and backups.
6. Roll out via canary or rolling update per deployment policy.
7. Run health checks and read-only or tightly controlled production smoke tests.
8. Observe metrics/logs/traces throughout the release observation window.
9. Expand rollout once error rates and critical flows stabilize.
10. Record the release outcome and link it to the change record.

Production smoke tests should minimize side effects. Never create repositories or deploy new resources purely to test production without a clear test plan and cleanup owner. Prefer fixture entities and read-only or pre-approved pipeline runs.

### 11.1. Pipeline Pseudocode

Provider-neutral example illustrating stage ordering; translate actual syntax to GitHub Actions, GitLab CI, Jenkins, or your active system:

```text
on pull_request:
  lint
  typecheck
  unit_tests
  config_check
  build_all
  build_image
  scan_image

on merge_to_release_branch:
  build_and_publish_immutable_image
  record_image_digest
  deploy_staging_using_digest
  wait_for_rollout
  check_readiness_and_liveness
  run_catalog_smoke
  run_auth_and_permission_smoke
  run_scaffolder_sandbox_flow
  verify_techdocs
  verify_ci_status_integration
  observe_metrics_and_logs
  require_release_approval
  promote_same_image_digest
  deploy_production
  run_production_read_only_smoke
```

Place approvals at the exact points required by release governance. Approvals do not replace test evidence; approvers must inspect digests, test reports, migration statuses, and rollback plans.

## 12. Hands-On Exercise: Deploying DEVOPS_BACKSTAGE to Staging

**Context:** The Platform Engineering team is preparing a Backstage release featuring Catalog plugin changes, a custom Scaffolder action, and CI/CD integration updates. You need to deploy to staging and verify the end-to-end service creation flow from form to repository, Catalog, TechDocs, and pipeline.

### Tasks

1. Select a commit SHA and run lint, typecheck, tests, and config validation.
2. Build frontend/backend and the container image.
3. Scan the image, store the SBOM if required by process, and record the image digest.
4. Provision staging namespace, PostgreSQL, TechDocs bucket, and OAuth client.
5. Inject database, OAuth, and SCM secrets from the secret manager.
6. Run backward-compatible migrations and inspect database status.
7. Deploy the exact image digest to staging.
8. Wait for rollout and check readiness/liveness.
9. Sign in with developer and platform maintainer test identities.
10. Test permissions for one allowed action and one denied action.
11. Locate a fixture entity in the Catalog, verifying owner and relations.
12. Run a template creating a repository in the SCM sandbox.
13. Confirm task status, repository contents, and Catalog ingestion.
14. Run a sandbox CI pipeline and confirm status appears in Backstage.
15. Confirm the TechDocs site is published and opens from the entity page.
16. Collect logs, metrics, trace IDs, and test evidence.
17. Evaluate release gates; decide to promote or roll back.
18. Clean up test resources according to the recorded resource ID list.

### Release Report Template

```markdown
# DEVOPS_BACKSTAGE Staging Release Report

## Release identity
- Release:
- Commit SHA:
- Image tag:
- Image digest:
- CI run:
- Deployment revision:
- Backstage version:

## Environment
- Staging URL:
- Namespace:
- Database:
- Auth provider:
- TechDocs bucket/prefix:
- SCM sandbox:
- CI provider:

## Pre-deploy gates
- Lint:
- Typecheck:
- Unit tests:
- Config validation:
- Build:
- Image scan:
- Migration compatibility:

## Deployment
- Rollout:
- Readiness:
- Liveness:
- Pod restarts:
- Database migration:
- Config/secrets validation:

## Critical flows
- Frontend/backend:
- Catalog entity:
- Catalog ingestion:
- Authentication:
- Permission allow:
- Permission deny:
- Scaffolder task ID:
- Sandbox repository:
- CI run ID:
- TechDocs entity/page:

## Observability
- Error rate:
- Latency:
- Catalog processing:
- Scaffolder duration:
- Database connections:
- Trace IDs:
- Relevant log references:

## Release decision
- Gate result:
- Known differences from production:
- Risks:
- Rollback image digest:
- Database recovery plan:
- Decision owner:
- Decision timestamp:
```

### Self-Assessment Criteria

- Can trace the image digest back to the exact commit and pipeline run.
- Staging uses isolated database, auth client, secrets, and storage.
- Deployment completes and health probes operate properly.
- Catalog entities and ingestion are verified.
- Authentication identities and permission allow/deny rules are tested.
- Scaffolder creates a sandbox repository and task completes.
- CI status and TechDocs site render accurately on the entity.
- Logs, metrics, traces, and test evidence are captured.
- Release gate, rollback image, and database recovery plan exist.
- The exact artifact tested on staging is promoted.

## 13. Connection to DEVOPS_BACKSTAGE Capabilities

The staging workflow verifies that all developer portal components operate together:

- **Software Catalog:** confirms entity ingestion, ownership, and relations have not regressed.
- **Software Templates:** confirms forms, actions, publishing, and task logs work in a sandbox.
- **TechDocs:** confirms CI generate/publish and portal reading of documentation.
- **Authentication and Permissions:** confirms user identities, group memberships, and policies.
- **CI/CD integrations:** confirms pipeline statuses, webhooks, or polling update accurately.
- **Plugin ecosystem:** confirms frontend routes, backend APIs, and external dependencies.
- **Platform operations:** confirms databases, health checks, observability, deployments, and rollbacks.

Staging is only valuable when tests mirror realistic user behavior and permissions. Tying each outcome to commits, image digests, identities, entities, tasks, or pipeline runs enables release teams to make evidence-based decisions and recover safely.

## References

Official Backstage documentation:

- [Setting up CI](https://backstage.io/docs/getting-started/ci/): lint, typecheck, tests, deprecation checks, config validation, and build.
- [Deploying Backstage to production](https://backstage.io/docs/next/golden-path/deployment/): Docker image, PostgreSQL, authentication, deployment, and monitoring.
- [Deploying with Kubernetes](https://backstage.io/docs/deployment/k8s/): Backstage stateless deployment, external PostgreSQL, Kubernetes resources, and rollout.
- [Root Health Service](https://backstage.io/docs/backend-system/core-services/root-health/): readiness and liveness endpoints.
- [Monitoring your deployment](https://backstage.io/docs/golden-path/deployment/monitoring/): OpenTelemetry, metrics, structured logs, and health checks.
- [Software Templates](https://backstage.io/docs/features/software-templates/): template execution and task lifecycle.
- [Writing Tests for Actions](https://backstage.io/docs/features/software-templates/writing-tests-for-actions/): testing custom actions and mock contexts.
- [Configuring CI/CD to generate and publish TechDocs sites](https://backstage.io/docs/features/techdocs/configuring-ci-cd/): building/publishing TechDocs from CI.
- [TechDocs Configuration](https://backstage.io/docs/features/techdocs/configuration/): local/external builders and publishers.
- [Sign-in Identities and Resolvers](https://backstage.io/docs/auth/identity-resolver/): mapping external identities to Backstage users.
- [Authentication Troubleshooting](https://backstage.io/docs/auth/troubleshooting/): provider and sign-in resolver errors.
- [The Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/): Catalog ingestion, processing, and entity errors.
