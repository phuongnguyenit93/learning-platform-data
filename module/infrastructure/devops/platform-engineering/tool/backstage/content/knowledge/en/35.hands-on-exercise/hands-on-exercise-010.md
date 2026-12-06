# Practicing Integration Failures, Upgrades, and Portal Recovery with Evidence

> **Chapter:** Hands-on Exercise  
> **Module:** DEVOPS_BACKSTAGE  
> **Scope:** practicing operations of a Backstage developer portal featuring Software Catalog, ownership metadata, Software Templates, TechDocs, plugins, and DevOps integrations; testing integration failures, controlled upgrades, recovery, and capturing evidence for release decisions.

## 1. Exercise Objectives

This lab simulates an internal portal operations drill. Learners perform exercises in an isolated development or staging environment where backend logs, databases, Git sources, the identity provider, and TechDocs storage can be observed.

After this lesson, learners will be able to:

1. Map Backstage components and dependencies to inspect when the portal experiences an incident.
2. Identify whether an error belongs to the Catalog, authentication/identity, Software Templates, TechDocs, plugins, or connections to DevOps tools.
3. Gather evidence from the UI, backend logs, Catalog entities, Scaffolder tasks, build logs, and Kubernetes status.
4. Rehearse controlled integration failures, restore configuration, and verify related functionality.
5. Plan upgrades for Backstage and plugins/dependencies, verifying config and database migrations before rollout.
6. Roll out a new version, verify critical flows, and execute rollback or roll-forward depending on data state.
7. Write a release record capturing timestamps, versions, operator, test results, decision, and remaining risks.

**Lab principle:** induce only one deliberate fault at a time, capture state before fixing, record the exact change made, and verify results after recovery. Never introduce test faults or test tokens into a production portal.

## 2. Scenario and System Diagram

A platform team operates a portal named Developer Hub. The portal provides:

- **Software Catalog:** directory of Components, APIs, Systems, Resources, and Groups; each entity has an owner and metadata so users find services, responsible teams, and related docs.
- **Software Templates / Scaffolder:** creates repository skeletons, applies standard configs, and registers new entities in the Catalog.
- **TechDocs:** builds documentation from repositories and renders it in the portal.
- **Plugins:** frontend and backend plugins for observing pipelines, deployments, or operational info.
- **Identity and access:** sign-in via the organizational identity provider, user/group mapping, and access control.
- **Integrations:** connections to SCM, CI/CD, Kubernetes, ticketing systems, or internal services.

Logical dependency flow:

~~~text
Developer
   |
   v
Backstage frontend
   |
   v
Backstage backend
   |------ Auth / Identity provider
   |------ Software Catalog ------ SCM repositories / catalog-info.yaml
   |------ Scaffolder ------------ SCM API / repository permissions
   |------ TechDocs -------------- docs source / generator / publisher storage
   |------ Custom plugins -------- CI/CD / Kubernetes / internal APIs
   |
   +------ PostgreSQL (if using production-style config)
   +------ Secret/configuration provider
~~~

This diagram does not imply every Backstage installation shares the same topology. Some plugins run tasks inside the backend while others use external services; TechDocs may build in CI or in the backend depending on architecture; databases and publishers depend on the actual deployment configuration.

### 2.1. Lab Assumptions

- Access to the Backstage portal source repository and read access to deployment configurations.
- A staging Kubernetes namespace or equivalent environment.
- An SCM sandbox, a test identity tenant or test accounts, a staging database, and TechDocs storage.
- At least one Catalog entity, one template, one TechDocs documentation set, and one integrated plugin to test.
- Permission to inspect logs and deployment status; secret modifications are performed by authorized personnel.
- No real user data, production tokens, or repositories containing sensitive source code are used in the lab.

If the portal runs on VMs or managed services, substitute Kubernetes commands with equivalent observation commands; functional verification steps remain the same.

## 3. Preparing and Recording the Baseline

Before inducing errors, record the currently running release as a reference point.

### 3.1. Creating a Version Inventory

Collect:

| Component | Information to Record |
|---|---|
| Backstage app/backend | Git commit, image digest, package versions, and build timestamp |
| Plugins | Package names, versions, frontend/backend, related configuration |
| Node runtime/package manager | Versions required by the repository |
| Configuration | Config commit and list of secret references; do not record secret values |
| Database | Engine, schema/migration state, and most recent backup |
| Catalog | Entity count, failing entities, and location/provider sources |
| Scaffolder | Enabled templates, installed actions, and SCM permissions |
| TechDocs | Builder, publisher, storage, and latest build results |
| Integrations | SCM/CI/CD/Kubernetes/identity endpoints and check status |
| Runtime | Namespace, Deployment, replicas, resource requests/limits, Service, and Ingress |

Save the inventory in the lab release record. If the running image digest, commit, or config cannot be determined, there is no reliable baseline to begin an upgrade.

### 3.2. Checking Current Health

With Kubernetes, substitute namespace, labels, and Deployment names for your environment:

~~~bash
kubectl config current-context
kubectl -n backstage-staging get deploy,rs,pods,svc,ingress
kubectl -n backstage-staging rollout status deployment/backstage --timeout=5m
kubectl -n backstage-staging get events --sort-by=.lastTimestamp
kubectl -n backstage-staging get pods -l app=backstage -o wide
~~~

Select a Pod and inspect logs for the actual container:

~~~bash
kubectl -n backstage-staging logs pod/BACKSTAGE_POD -c backstage --since=15m
~~~

Health endpoint paths depend on plugins and backend configuration. If the environment exposes a health check endpoint, query the configured URL and record status/latency. Do not treat a single HTTP 200 as proof that all plugins are healthy.

### 3.3. Baseline Smoke Tests

Execute with a test account carrying appropriate permissions:

- Sign in and sign out.
- Search for a Component in the Catalog; open the entity and verify owner, lifecycle, repository, and TechDocs link.
- Open the Catalog entity page and confirm plugin cards show data.
- Run a template in the sandbox to create a trial repository or advance to a configured safe step.
- Open TechDocs and confirm a page shows the latest content.
- Open a DevOps plugin and query a test pipeline/deployment.
- Test permissions: regular users see or perform only granted actions.

Record PASS/FAIL results, URLs or entity refs, task IDs, commit/release IDs, and timestamps. Never save cookies, access tokens, or secrets in screenshots or attached logs.

## 4. Preparing Recovery Capabilities Before Upgrading

Backstage is an application with config, packages, plugins, a database, and integrated external data. Restoring an image without restoring matching config or database compatibility can keep the portal broken.

### 4.1. Creating a Restore Point

Before upgrading:

1. Record the running Git commit and portal image digest.
2. Save a secret-free copy of the configuration; record secret names and secret manager versions/references.
3. Take a consistent database backup using the mechanism of the database in use.
4. Verify backup completion, timestamp, and database/schema scope.
5. Define how to restore into an isolated staging database; if possible, perform a test restore.
6. Confirm TechDocs files can be rebuilt from source or publisher storage has appropriate backups.
7. Keep catalog sources, template sources, and plugin configs in Git.
8. Record lab RTO/RPO or recovery targets agreed upon by the operations team.

Do not print or commit tokens. Secrets should be injected via Secrets/Kubernetes Secrets/external secret managers with least-privilege read permissions.

### 4.2. Distinguishing Types of Protected Data

| Data | Recovery Source | Post-Recovery Check |
|---|---|---|
| Catalog entities | `catalog-info.yaml`, entity providers/locations, and catalog database | Entities ingest cleanly; owner and relations are accurate |
| Templates | Repository holding templates and action configs | Templates render; tasks execute with right permissions |
| TechDocs | Markdown/MkDocs source and publisher storage | Build/publish succeed; portal reads pages |
| Plugin config | Git/configuration source and secret references | Plugins start and call right endpoints |
| Identity mapping | Auth resolver config, user/group entities, and IdP | Sign-in, identity, and permissions are accurate |
| Scaffolder task state | Database and task state per deployment setup | Needed task history remains accessible |
| Database | Database backup/restore | Schemas, migrations, and plugin reads/writes work normally |

Do not assume all Catalog or TechDocs content lives solely in the database. Authoritative sources for entities, docs, and config must be mapped to the actual architecture.

## 5. Rehearsing Catalog and Ownership Metadata Failures

### 5.1. Inducing a Controlled Fault

In the sandbox, choose one fault to inject:

- A catalog location pointing to a wrong repository path or missing catalog descriptor file.
- Repository denying read access to the integration token.
- Entity missing the `owner` field or pointing to a non-existent Group.
- Entity provider failing to sync due to permissions or endpoint config.

Do not bulk-delete entities or modify production repositories to simulate faults.

### 5.2. Diagnosis

1. Locate the failing entity or location in the Catalog UI.
2. Record entity ref, origin/location, and error message.
3. Inspect the catalog descriptor in the repository, typically `catalog-info.yaml`.
4. Verify repository read permissions of the integration identity.
5. Check backend logs around the refresh/ingestion timestamp.
6. Distinguish source fetch errors, descriptor parse errors, schema validation errors, and unresolved relations.

Minimal Component descriptor example:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
  description: Order processing API
  annotations:
    github.com/project-slug: example-org/orders-api
spec:
  type: service
  lifecycle: production
  owner: group:default/platform-team
~~~

This example uses an illustrative GitHub annotation; if the organization uses GitLab or another SCM, annotations and integrations must match the corresponding plugin. The owner entity reference must point to a valid Group already present in the Catalog.

### 5.3. Recovery and Verification

- Fix the location/descriptor or grant minimal read permissions to the integration identity.
- Refresh the location/entity via supported administrative actions in the portal.
- Wait for ingestion to complete and re-read entity status.
- Confirm owner resolves to a real Group, relations display properly, and the repository link opens.
- Re-run Catalog smoke tests with a standard user account.

**Evidence to capture:** entity ref, location, pre-fix error, commit fixing descriptor/config, refresh timestamp, and post-recovery status. Redact tokens and credentials from evidence.

## 6. Rehearsing Sign-In and Identity Mapping Failures

### 6.1. Scenario

Use a test tenant/account to simulate an error such as mismatched callback URL, misconfigured provider, unmapped user resolver, or unsynced Group membership.

Do not disable authentication to "quick-fix" the portal, and do not grant admin permissions to all users to bypass the error.

### 6.2. Investigation Procedure

1. Record provider, environment, timestamp, test user, and failing sign-in step.
2. Check redirect/callback URLs configured in both Backstage and the identity provider.
3. Check client ID/issuer/audience against provider docs; verify secret presence and version only, never print values.
4. Read auth backend logs and sanitized callback errors.
5. Check sign-in resolvers and rules mapping identity to user entities.
6. Verify user/group entities exist in the Catalog and memberships are accurate.
7. Confirm permission policies are not unintentionally denying or over-granting access.

### 6.3. Post-Fix Verification

- Test accounts can sign in.
- Identities map to the right user entities.
- Required Group/owner relations resolve.
- Standard and admin accounts hold role-appropriate permissions.
- Signing out and back in leaves no stale error sessions.
- Sensitive actions remain denied when an account lacks permission.

Record provider, simulated test user, resolver rule revision, and results. Never store sensitive IDs, cookies, tokens, or personally identifiable claim contents.

## 7. Rehearsing Software Templates / Scaffolder Failures

### 7.1. Failure Scenario

A template creates a service repository, but the task fails during publish or Catalog registration. Possible causes include:

- Template skeleton missing files or malformed structure.
- Required action not installed/registered in the right backend package.
- Integration credentials lacking permission to create repositories.
- Required parameters missing or failing validation.
- Repository created, but Catalog registration failed.
- Permission policy blocking the user from running the template or invoking an action.

### 7.2. Task-Level Diagnosis

1. Open the Scaffolder task and record the task ID.
2. Identify the last succeeded step and first failed step.
3. Read step logs; determine whether the error is input, action, SCM API, or Catalog registration.
4. Inspect template YAML and parameter schema.
5. Confirm the action is registered in the appropriate backend package.
6. Check SCM integration and service identity permissions.
7. Check whether the repository was partially created before retrying.

Never blindly rerun a publish task without checking repository state, as doing so can create duplicate repositories or unintended side effects.

### 7.3. Recovery

Fix the template/action/config in a lab branch; verify with a test account. Re-run the template with a new unique repository name in the sandbox. Confirm:

- The task finishes cleanly and steps emit logs.
- The repository is created with the expected skeleton, README, and catalog descriptor.
- The entity is registered and resolves its owner.
- Required TechDocs files are present.
- Unauthorized users cannot execute actions bypassing policy.

Example template metadata excerpt:

~~~yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: basic-service
  title: Create basic service
spec:
  owner: group:default/platform-team
  type: service
  parameters:
    - title: Service details
      required:
        - name
      properties:
        name:
          title: Service name
          type: string
  steps:
    - id: fetch
      name: Create skeleton
      action: fetch:template
      input:
        url: ./skeleton
        values:
          name: PARAMETER_NAME_FROM_INPUT
~~~

This snippet illustrates template structure, not a complete template for publishing repositories. Publish and catalog register actions must be added per your SCM, plugins, and environment policies.

## 8. Rehearsing TechDocs and DevOps Plugin Failures

### 8.1. TechDocs

**Scenario:** TechDocs pages fail to update or return errors after repository changes.

Inspect in order:

1. Does the repository contain a `docs` directory and MkDocs config file matching project standards?
2. Does navigation point to existing files?
3. Can MkDocs dependencies/themes/plugins install in the build environment?
4. Can the generator build docs from source?
5. Does the publisher have write permissions to target storage?
6. Does the Backstage backend have read access to the exact publisher storage?
7. Does the Catalog entity carry TechDocs annotations/metadata matching the organization's deployment?

Run the generator in the exact repository and matching CI environment:

~~~bash
npx @techdocs/cli generate --no-docker
~~~

This command illustrates only the case where CLI and dependencies are installed and the build environment supports non-Docker mode. Use the exact build/publish commands of your active pipeline for end-to-end verification; publisher and storage parameters depend on actual configuration.

After fixing, confirm the build succeeds, artifacts publish, portal pages show updated content, and internal links are unbroken. Do not conclude TechDocs is recovered merely because Markdown files exist in the repository.

### 8.2. DevOps Integration Plugins

**Scenario:** A plugin renders a page but fails to load pipeline/deployment data.

Categorize symptoms:

| Symptom | Area to Inspect |
|---|---|
| Frontend route does not exist | Plugin page/route not registered or wrong path |
| UI loads but API returns 404 | Backend plugin/router not mounted or API path mismatch |
| API 401/403 | Identity, permission policy, or integration credentials |
| API 5xx/timeout | Backend plugin, proxy, DNS, network, or external service |
| Stale data | Cache, polling, webhooks, or data synchronization |
| Only one entity fails | Entity annotation/metadata or repository/project access permissions |

Check integration config and secret references, endpoints, TLS trust, network policies, and API permissions. Run read-only test requests if supported. Never swap in production tokens during drills.

After fixing, verify the plugin returns data for the right project/repository, refresh latency is reasonable, and users see only resources they are permitted to access.

## 9. Practicing a Controlled Backstage Upgrade

Upgrading the portal can change packages, backend plugins, config, database migrations, and UI. Never upgrade an arbitrary individual package without checking the compatibility matrix of your release line.

### 9.1. Planning the Upgrade

1. Select the target release from official Backstage release notes and migration guides along with related plugins.
2. Record current and target versions of core packages, app/backend, plugins, and integration libraries.
3. Read breaking changes, deprecated APIs, runtime requirements, and migration notes.
4. Check whether custom plugins depend on changed APIs.
5. Check config for auth, catalog providers, scaffolder actions, TechDocs publisher, and integrations.
6. Identify database migrations and deployment ordering.
7. Choose a rollout strategy matching portal topology; plan how to preserve compatibility across backend instances if running multiple replicas.

Do not guess target versions from examples in this guide. Use the release line approved by the project team and pin packages via the repository lockfile.

### 9.2. Verifying in an Upgrade Branch

In the Backstage repository, run steps matching your project's actual package manager and scripts. Example:

~~~bash
yarn install --immutable
yarn tsc
yarn lint
yarn test
yarn build:all
~~~

Scripts may vary by repository layout; if a script does not exist, run commands declared in `package.json` and the project's pipelines. Never skip typecheck/test failures just to produce an image.

Next:

- Validate configuration using the validation tool of your Backstage version.
- Build frontend/backend and container image from the same commit.
- Scan dependencies/images per organizational policy.
- Verify frontend and backend plugins are registered accurately.
- Test Catalog, Scaffolder, TechDocs, and auth in staging.
- Verify database migrations per plugin/release guides; determine whether migrations are backward-compatible with old binaries.

### 9.3. Staging Deployment

- Use a staging database restored from an appropriate snapshot or simulated data.
- Deploy the new image using an immutable digest.
- Observe Pods/Deployment and backend logs.
- Re-run all smoke tests from Section 3.
- Test the integration flows from Sections 5–8.
- Run a safe Scaffolder task and TechDocs build/publish.
- Compare failing entity counts, portal load time, error rate, and plugin task failures against the baseline.

Advance to production only when all mandatory gates pass and owners have reviewed the evidence.

### 9.4. Production Rollout and Post-Deployment Checks

With Kubernetes, example Deployment observation:

~~~bash
kubectl -n backstage-prod rollout status deployment/backstage --timeout=10m
kubectl -n backstage-prod get deploy,rs,pods -l app=backstage
kubectl -n backstage-prod get events --sort-by=.lastTimestamp
~~~

Post-rollout, run smoke tests from user access paths. Verify:

- Sign-in, identity resolver, and permissions.
- Catalog ingestion, entity owners, and relations.
- Scaffolder task in the sandbox.
- TechDocs generation/publishing and rendering.
- Frontend/backend plugins and DevOps integrations.
- Backend logs, latency, error rates, restarts, and database connections.
- Scheduled tasks, caches, and background tasks execute the expected number of times.

If running multiple backend replicas, check scheduled tasks, locks, caches, and background tasks per implementation specifics to prevent duplicate execution or contention. Never assume replica scaling is automatically safe for all plugins.

## 10. Rehearsing Rollback vs. Roll-Forward Decisions

### 10.1. When Application Rollback May Be Appropriate

Roll back image/config to a known-good release when:

- The failure is in the new binary or new configuration.
- Database migrations remain compatible with the old binary.
- Old secrets and endpoints remain valid.
- Running plugins/tasks can resume or be handled safely.
- The old version's image digest and config are available.
- Reverting does not discard data written since the release.

After rolling back, re-run smoke tests and verify backend logs, Catalog, auth, Scaffolder, TechDocs, and plugins.

### 10.2. When Roll-Forward or Separate Data Recovery Is Needed

If a migration dropped/altered schema structures such that the old version cannot run, or new data was written in an incompatible format, rolling back the image can worsen the outage. In that case:

1. Halt the rollout or restrict usage of the failing feature.
2. Preserve evidence and determine when the error began.
3. Assess database migrations, in-flight tasks, and impacted data.
4. Choose a compatible forward fix or an approved restore/compensation procedure.
5. Reconcile data after recovery and verify dependent plugins.

Restoring a database from backup can lose valid changes written after the backup timestamp. Execute in the lab only per prepared scenarios; production requires formal data recovery procedures and accountable owner decisions.

### 10.3. Decision Table

| Symptom | Initial Action | Confirmation Criteria |
|---|---|---|
| New image crashes, schema unchanged | Roll back image/config | Old version Ready, portal smoke tests pass |
| Plugin fails due to endpoint config | Restore config revision or fix endpoint | Plugin API works and permissions remain accurate |
| Broken auth resolver | Fix resolver/identity mapping | Users/groups accurate, permission tests pass |
| Broken Catalog source | Restore location/credentials or descriptor | Entities ingest and owner relations are accurate |
| Scaffolder publish partially failed | Inspect repository/task state before retrying | No duplicate side effects, new task succeeds |
| TechDocs publisher failed | Restore permissions/storage and republish | Artifacts readable from portal |
| Incompatible database migration | Halt rollout, evaluate roll-forward/restore | Schema and data verified; do not rely solely on rollout status |

## 11. Evidence Bundle and Completion Criteria

Every incident in the lab must have a minimal record:

| Field | Required Information |
|---|---|
| Incident/Lab ID | Drill identifier |
| Portal release | Commit, image digest, package versions |
| Environment | Cluster/namespace or staging environment |
| Timestamps | Fault start, detection, fix start, recovery |
| Component | Catalog/Auth/Scaffolder/TechDocs/plugin/database/runtime |
| Symptoms | Observed errors and affected user/flow scope |
| Pre-fix evidence | Sanitized logs, entity refs, task IDs, build IDs, events |
| Root cause | Config, permissions, code, dependency, migration, or data |
| Change applied | Commit/config revision/secret version reference changed |
| Post-fix checks | Smoke tests, API results, entity state, task results, docs pages |
| Decision | PASS / FAIL / HOLD / ROLLBACK / ROLL-FORWARD |
| Operator | Operating account/role per audit policy |
| Remaining risks | Untested dependencies, data limits, or manual steps |

Never put tokens, passwords, private keys, cookies, access tokens, or personal data into records. When proving credentials were used properly, record only secret references/versions and permission test results.

### 11.1. PASS Gate

The lab passes only when:

- Baseline and release identity are fully documented.
- Test faults are induced in an isolated environment and are reproducible.
- Root causes are identified via appropriate logs/state.
- Catalog owners, identity, Scaffolder, TechDocs, and plugins are verified within lab scope.
- The upgrade is built/tested/staged with a migration plan.
- Rollback or roll-forward is executed in the lab environment.
- Post-recovery smoke tests pass with no remaining critical errors.
- Evidence is thorough enough for another engineer to review and reproduce the decision.

If logs are missing, the running release cannot be identified, or database state cannot be verified, mark HOLD/INCONCLUSIVE instead of PASS.

### 11.2. End-of-Exercise Checklist

- [ ] Dependency diagram and release inventory exist.
- [ ] Portal baseline and smoke tests are recorded.
- [ ] Backup/restore plan exists and restore point is verified.
- [ ] Catalog/ownership fault was rehearsed.
- [ ] Auth/identity fault was rehearsed and permissions verified.
- [ ] Scaffolder task failure was rehearsed, checking side effects before retry.
- [ ] TechDocs build/publish failure was rehearsed.
- [ ] Frontend/backend plugins and integrations were verified.
- [ ] Release notes, package compatibility, and database migrations were checked.
- [ ] Build/test/staging completed before production rollout.
- [ ] Post-upgrade functionality was verified.
- [ ] Rollback or roll-forward was rehearsed with data verified.
- [ ] Evidence, decision, operator, and remaining risks are recorded.

## 12. Self-Assessment Questions

1. Why can a Catalog entity appear while its owner relation still fails to resolve?  
   *Because the owner may point to a Group not yet ingested, wrong namespace/kind/name, or invalid metadata.*

2. When a Scaffolder task fails at the publish step, why should you not click rerun immediately?  
   *The repository may have been partially created; inspect side effects and state first to avoid creating duplicates.*

3. Why does a successful TechDocs build not prove documentation is visible in the portal?  
   *The publish step, storage permissions, publisher configuration, and backend artifact reading still remain.*

4. Why should a portal never be recovered by disabling auth or granting broad admin permissions?  
   *That masks identity bugs and introduces privilege escalation risks; fix the resolver/provider and verify permissions.*

5. When can an image rollback be unsafe?  
   *When database migrations or data changed in a way no longer compatible with the old binary.*

6. What evidence proves a portal has truly recovered?  
   *Per-flow smoke tests, entity/task/docs states, plugin APIs, logs, metrics, and permission checks all pass after recovery.*

**The final output of this hands-on exercise** is an auditable release/incident record: operators know which portal version is running, which component failed, which change fixed it, which functions were verified, and why the decision to upgrade, roll back, or roll forward is safe in the tested environment.
