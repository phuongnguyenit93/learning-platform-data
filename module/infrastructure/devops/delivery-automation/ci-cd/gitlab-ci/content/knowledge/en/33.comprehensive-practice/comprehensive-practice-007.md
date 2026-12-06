# Adding a Production Step with Access Control and Shared Resource Locking

A pipeline can build and pass tests yet still not be qualified for production deployment. Production environments typically hold real data, serve live users, and share resources such as databases, clusters, load balancers, or registries. If any developer can trigger a deploy, if jobs rely on long-lived credentials, or if two pipelines mutate the same resource concurrently, even a valid change on a development branch can disrupt production.

This lesson belongs to the **Comprehensive Practice** chapter of the module **Designing GitLab CI/CD Pipelines with `.gitlab-ci.yml`**. Learners will add a production stage to an existing pipeline, ensuring only verified releases on protected refs can request deployment; restricting who can deploy and approve; issuing short-lived credentials tied to job identity; serializing operations on shared resources; verifying outcomes; and maintaining controlled rollback paths.

This lab uses an application with two environments: staging deploys automatically from the default branch, while production deploys from release tags. Image names, URLs, scripts, and endpoints in the examples are project placeholders; replace them with real resources and verify in a test environment before using in production.

## 1. Objectives and Control Boundaries

A production deployment must enforce four boundaries simultaneously:

| Boundary | Question to Answer | GitLab or Deployment System Mechanism |
|---|---|---|
| Code and version | Which commit is permitted to reach production? | Protected branches, protected tags, pipeline rules, artifact provenance |
| People and permissions | Who can request, approve, and execute a deploy? | Protected environments, approval rules, blocking manual jobs |
| Identity and secrets | How does the job obtain production access? | Protected variables, external secrets, OIDC ID tokens, least privilege |
| Shared resources | How do we prevent two jobs from mutating a resource simultaneously? | `resource_group`, external locks, idempotent deployments |

These mechanisms complement one another. `rules` determine whether a job appears in the pipeline; protected tags/branches restrict who can create trusted refs; protected environments restrict who can deploy; approval rules enforce review; OIDC gives jobs verifiable identity; `resource_group` serializes deployment jobs within the same project.

Never treat a condition inside `.gitlab-ci.yml` as the sole security boundary. Anyone who can edit the pipeline file can alter its conditions. Deployment permissions must be enforced in GitLab settings and on the target system.

~~~mermaid
flowchart TD
    A[Reviewed commit] --> B[Protected release tag]
    B --> C[Build and test pipeline]
    C --> D[Immutable artifact and manifest]
    D --> E[Production job locked]
    E --> F[Approval on protected environment]
    F --> G[Operator runs manual job]
    G --> H[OIDC issues job identity]
    H --> I[Resource group holds production lock]
    I --> J[Deploy and smoke test]
    J --> K{Health check passes?}
    K -- Yes --> L[Record deployment]
    K -- No --> M[Controlled rollback]
~~~

## 2. Defining the Release Flow Before Writing YAML

In this lab, the pipeline follows this flow:

- Merge requests run lint and unit tests.
- Pipelines on the default branch build artifacts and deploy to staging once integration tests pass.
- A release manager creates a tag formatted as `vMAJOR.MINOR.PATCH` from a reviewed commit.
- The release tag pipeline re-runs checks, builds artifacts, and runs integration tests.
- The production job appears as manual and is blocked by the protected environment/approval policy.
- An authorized operator runs the job after approvals are satisfied.
- The job acquires production access via OIDC, validates artifacts, acquires the resource lock, deploys, and runs smoke tests.
- The deployment record captures commit, tag, pipeline ID, artifact digest, triggering user, and outcome.

Never rebuild source code during the production step. Build once, test that artifact, and promote that exact artifact across environments. Rebuilding in production can yield a different binary if dependencies, toolchains, or external inputs change.

### Artifacts and Provenance

Artifacts must be tied to a specific commit. At a minimum, record:

- `CI_COMMIT_SHA`: source commit.
- `CI_COMMIT_TAG`: release tag, if triggered by a tag.
- `CI_PIPELINE_ID`: pipeline that produced the artifact.
- SHA-256 checksums of output files or image digests.
- Toolchain and build image versions used.
- Lint, unit test, and integration test results.

Pipeline artifacts work well for passing files between jobs in the same pipeline. To retain releases beyond artifact expiration, publish immutable versioned packages or digest-pinned container images to a registry. Never use mutable tags like `latest` as release identifiers.

## 3. Protecting Branches, Tags, and the Production Environment

### Protected Branches and Protected Tags

Before configuring the production job:

1. Protect the default branch, such as `main`.
2. Require merge request reviews and passing pipelines before merging.
3. Protect release tags matching `v*`.
4. Allow only Release Managers or the release group to create release tags.
5. Never allow fork pipelines or unprotected branches to receive production credentials.

Tags are trustworthy only when tag creation permissions are controlled. If any developer can create tag `v1.2.3`, checking `CI_COMMIT_TAG` provides no security guarantee.

The release process should verify that tags point to commits merged into the release branch. You can require signed tags and verify signatures during verification if your organization uses signed tags.

### Protected Environment

Create an environment named `production` and protect it under **Settings > CI/CD > Protected environments**.

Recommended settings:

| Setting | Recommended Value |
|---|---|
| Environment | `production` |
| Allowed to deploy | Release Operators group or operations owners |
| Approvers | Security/QA/Operations groups per policy |
| Required approvals | e.g., 2 approvers from designated groups |
| Self-approval | Keep default disallowing pipeline triggerers from approving their own deployments |
| Deployment tier | `production` in YAML |

Include only individuals who genuinely need deployment rights. Someone permitted to create release tags does not automatically need production deploy access. If a group only needs approval rights, do not grant them code or runner modification privileges.

Protected environments and deployment approvals are currently Premium/Ultimate features. Resource groups and OIDC ID tokens are available across Free, Premium, and Ultimate. If a project is on a tier that lacks protected environments/approval rules, implement equivalent authorization on the deployment target or upgrade before relying on GitLab approvals as enforcement.

### Deployment Approvals vs. Manual Jobs

`when: manual` requires an authorized user to click run on the job. Approval rules add an explicit approval layer on the protected environment. When using both:

1. The production deployment is blocked awaiting required approval rules.
2. Authorized approvers review deployment details and grant approval.
3. Once approved, the job still waits for an operator to click **Run**.
4. GitLab verifies deploy permissions on the protected environment before starting the job.

Therefore, approvals do not automatically deploy the application. Ensure the required approval count is smaller than the pool of eligible deployers/approvers configured, or deployments could become permanently deadlocked.

## 4. Designing Least-Privilege Access for Production Jobs

A production job needs only specific permissions: read artifacts, obtain deployment credentials, update the target service/namespace, and run health checks. Never grant full cloud account or cluster-admin privileges when a deploy only updates one application.

### Scoping Protected Variables Properly

If you must use CI/CD variables:

- Mark variables as **Protected** so only protected refs receive their values.
- Use **Masked/Hidden** to reduce exposure in logs and UI where GitLab supports it.
- Set environment scope to `production` if only production jobs need the variable.
- Never store secrets in YAML, the repository, dotenv artifacts, or job outputs.
- Rotate credentials and enforce expirations.
- Never share a single credential between staging and production.

Masking only obscures certain values in job logs. It does not prevent malicious code from reading or exfiltrating a secret. Anyone permitted to edit pipeline definitions on protected refs can modify scripts to access variables. Protecting branches/tags and reviewing pipeline changes remain essential.

### Preferring OIDC Over Long-Lived Secrets

GitLab can issue an ID token per job. The job presents this token to authenticate with a cloud provider or secrets manager. The external system validates the signature, audience, and claims before issuing short-lived credentials.

Example production job declaration:

~~~yaml
id_tokens:
  PROD_OIDC_TOKEN:
    aud: https://vault.example.com
~~~

In the script, the deploy tool reads `PROD_OIDC_TOKEN` from the environment to authenticate with Vault or a cloud identity provider. Never print the token, write it to log files, or pass it via command-line arguments.

Trust policies on the target system should restrict claims as tightly as the provider supports:

- Exact project ID or namespace ID.
- Protected ref (`ref_protected` equals `true`).
- Release tag or permitted ref path.
- Protected environment (`environment_protected` equals `true`).
- Deployment tier equals `production`.
- Audience matching the authentication service verbatim.

Do not rely solely on `sub` with project paths when stable IDs like `project_id` are available; project paths can change if groups or projects are renamed. Never reuse the same audience across unrelated systems.

~~~mermaid
sequenceDiagram
    participant G as GitLab CI
    participant R as Runner job
    participant V as Vault / Cloud IAM
    participant P as Production
    G->>R: Issue job-scoped ID token
    R->>V: Send token with explicit audience
    V->>V: Verify signature, claims, and policy
    V-->>R: Issue short-lived credentials
    R->>P: Deploy with least privilege
    P-->>R: Return status and health
    R->>G: Record deployment result
~~~

OIDC does not automatically restrict permissions on its own. Vault/cloud trust policies must validate claims, and attached policies must grant only the required role, namespace, resource, or API actions.

## 5. Locking Shared Resources with `resource_group`

Multiple pipelines can build and test concurrently, but not every deployment can run in parallel. Two jobs updating production simultaneously can overwrite configurations, collide on migrations, or let an older version replace a newer deployment.

Add `resource_group` to jobs touching that shared resource:

~~~yaml
deploy_production:
  stage: deploy
  resource_group: production
  script:
    - ./ci/deploy-production.sh
~~~

Jobs sharing the same resource group within the same project execute sequentially. Other build and test jobs continue running in parallel; only deployment steps contending for the resource wait.

A project can define separate resource groups:

| Resource Group | Protected Resource |
|---|---|
| `production` | Application production deployment |
| `production-db` | Database migrations or schema changes |
| `staging` | Staging deployment |
| `terraform-state-prod` | Production state/infrastructure changes |

If migrations and deploys both modify the same production system, consider sharing a resource group or defining explicit dependencies so migrations and deployments do not overlap.

### Choosing a Process Mode

Resource groups support four process modes:

| Mode | Ordering | When Appropriate |
|---|---|---|
| `unordered` | Any ready job can run next | Order does not matter |
| `oldest_first` | Lower pipeline ID prioritized | Sequential releases ordered by pipeline creation |
| `newest_first` | Higher pipeline ID prioritized | Prioritizing newer pipelines; all deploy jobs must be idempotent |
| `newest_ready_first` | Higher pipeline ID among ready jobs prioritized | Prioritizing newer releases without waiting on newer unready pipelines |

`resource_group` defaults to `unordered`. Process mode is configured via the Resource Groups API, not inside `.gitlab-ci.yml`.

Example changing process mode via the API from a protected admin environment:

~~~bash
curl --request PUT \
  --header "PRIVATE-TOKEN: $GITLAB_ADMIN_TOKEN" \
  --data "process_mode=newest_ready_first" \
  "$CI_API_V4_URL/projects/$PROJECT_ID/resource_groups/production"
~~~

This command is an administrative example. Never put admin tokens inside application pipelines. Run it from an authorized admin account and confirm the resource group updated.

`newest_ready_first` only changes the dequeue order for waiting jobs. It does not automatically cancel older deployment jobs. An older job can still execute after a newer job finishes if it remains queued. Therefore, if stale releases must never deploy, scripts must perform freshness checks before mutating production and reject versions older than the active one.

### Limitations of `resource_group`

Resource groups are scoped per project. If three separate projects deploy into the same database or cluster, each project has its own `production` resource group; they do not mutually lock each other.

For resources shared across multiple projects, use one of these approaches:

- A central deployment project that owns all production locks.
- A single deployment orchestrator receiving requests from projects.
- A distributed lock on the target system with lease, owner, and timeout.
- Compare-and-swap APIs or version checks on the deployment platform.

Never assume a single project's resource group protects a shared organization-wide database.

## 6. End-to-End Sample Pipeline

The following example uses branch pipelines to deploy staging and release tag pipelines to deploy production. Replace images, scripts, and URLs with your project's resources.

~~~yaml
stages:
  - verify
  - build
  - test
  - deploy

lint:
  stage: verify
  image: registry.example.com/ci/node-toolchain:22.12
  script:
    - npm ci
    - npm run lint

unit_tests:
  stage: verify
  image: registry.example.com/ci/node-toolchain:22.12
  script:
    - npm ci
    - npm test

build_release:
  stage: build
  image: registry.example.com/ci/node-toolchain:22.12
  needs:
    - job: lint
      artifacts: false
    - job: unit_tests
      artifacts: false
  script:
    - npm ci
    - npm run build
    - find dist -type f -print0 | sort -z | xargs -0 sha256sum > release.sha256
    - printf '{"commit":"%s","pipeline":"%s","tag":"%s"}\n' "$CI_COMMIT_SHA" "$CI_PIPELINE_ID" "$CI_COMMIT_TAG" > release-manifest.json
  artifacts:
    name: "release-$CI_COMMIT_SHA"
    paths:
      - dist/
      - release.sha256
      - release-manifest.json
    expire_in: 30 days

integration_tests:
  stage: test
  image: registry.example.com/ci/node-toolchain:22.12
  needs:
    - job: build_release
      artifacts: true
  script:
    - ./ci/integration-tests.sh dist/
    - ./ci/verify-checksums.sh release.sha256

deploy_staging:
  stage: deploy
  image: registry.example.com/ci/deploy-toolbox:1.8
  needs:
    - job: build_release
      artifacts: true
    - job: integration_tests
      artifacts: false
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - when: never
  environment:
    name: staging
    url: $STAGING_URL
    deployment_tier: staging
  resource_group: staging
  script:
    - ./ci/verify-release-manifest.sh release-manifest.json "$CI_COMMIT_SHA"
    - ./ci/deploy-staging.sh dist/
    - ./ci/smoke-test.sh "$STAGING_URL"

deploy_production:
  stage: deploy
  image: registry.example.com/ci/deploy-toolbox:1.8
  needs:
    - job: build_release
      artifacts: true
    - job: integration_tests
      artifacts: false
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/'
      when: manual
      allow_failure: false
    - when: never
  environment:
    name: production
    url: $PRODUCTION_URL
    deployment_tier: production
  resource_group: production
  interruptible: false
  retry: 0
  id_tokens:
    PROD_OIDC_TOKEN:
      aud: https://vault.example.com
  script:
    - ./ci/verify-release-manifest.sh release-manifest.json "$CI_COMMIT_SHA"
    - ./ci/assert-release-not-stale.sh "$CI_COMMIT_SHA"
    - ./ci/deploy-production.sh dist/
    - ./ci/smoke-test.sh "$PRODUCTION_URL"
    - ./ci/record-deployment.sh release-manifest.json
~~~

### Reading the Pipeline

- `lint` and `unit_tests` run in the `verify` stage.
- `build_release` starts only after both verify jobs succeed.
- `integration_tests` receives the build artifact and verifies the exact output slated for release.
- `deploy_staging` appears only on the default branch pipeline; it receives the built artifact.
- `deploy_production` appears only on tags matching the release format. The job is manual and blocking.
- `environment.name: production` binds the job to the protected environment configured in GitLab.
- `resource_group: production` prevents two production jobs in the project from running concurrently.
- `interruptible: false` prevents auto-canceling an in-progress deployment.
- `id_tokens` provides an ID token with an audience scoped to Vault.
- Scripts check manifest integrity and release freshness before modifying production.

The `ci/*.sh` files in this example are project scripts that must be implemented and reviewed independently. The deploy script should read the OIDC token from the environment, obtain short-lived credentials from Vault/cloud, and never log tokens. `assert-release-not-stale.sh` should compare the release candidate against the active revision in the target system; when updating state, use conditional APIs or compare-and-swap so two operations cannot pass freshness checks concurrently.

### Why Does the Production Job Receive Artifacts Directly from Build?

The deploy job must use the exact artifact that was tested. Therefore, `needs` specifies `build_release` with `artifacts: true`. The integration test job acts purely as a status gate, so it uses `artifacts: false`.

Never rely on leftover files on a runner from an earlier job. Every job has its own workspace, and artifacts are GitLab's managed handoff mechanism. If artifacts expire before an operator approves, the production job cannot download the files. Choose an expiration covering your approval window or publish artifacts to an immutable package/registry if releases need longer retention.

## 7. Configuring the Production Environment and Approvals in GitLab

Once the pipeline creates the `production` environment, configure permissions in the project:

1. Open **Settings > CI/CD > Protected environments**.
2. Select **Protect an environment** and choose `production`.
3. Under **Allowed to deploy**, select only Release Operators or the team responsible for production.
4. Under **Approvers**, select independent approval groups such as Security and Operations.
5. Create an approval rule with the required approval count.
6. Leave self-approval disabled if policy mandates separation of duties.
7. Verify actual group memberships contain enough approvers and deployers.
8. Save and test with an unauthorized account to confirm deployment is denied.

Approvers should review:

- Commit SHA and release tag.
- Lint, unit test, and integration test results.
- Release manifest and artifact checksums.
- Database/schema changes included.
- Change ticket or release rationale.
- Rollback plan and health checks.
- Deployment window and designated owner.

Never approve solely based on tag name. A tag can point to the wrong commit if tag creation permissions are not protected.

## 8. Production Deployment Procedure

A controlled deployment should follow these steps:

**Step 1 — Validate the release ref.**

Verify the tag is protected, points to a reviewed commit, and the pipeline ran from a valid release tag. Never accept production deployments from merge request pipelines or arbitrary branches.

**Step 2 — Verify the artifact.**

Download artifacts from the build job in the same pipeline. Verify the manifest, commit SHA, and checksums before deploying. If using container images, deploy by the built/tested digest rather than a mutable tag.

**Step 3 — Wait for approvals.**

GitLab blocks the deployment job until protected environment approval rules are met. Operators review change details and approve.

**Step 4 — Operator runs the manual job.**

After approvals complete, an authorized deployer clicks Run. Never pass secrets via manual job variable fields. If configurable parameters are needed, use validated job inputs or controlled release metadata.

**Step 5 — Authenticate job identity.**

The job receives an OIDC ID token with the exact audience. Vault/cloud verifies claims and issues short-lived credentials scoped to update only the target application/environment.

**Step 6 — Acquire the resource lock.**

The job waits on `resource_group: production`. Once locked, the script checks that the release candidate is still valid and has not been superseded by a newer version.

**Step 7 — Deploy using a safe strategy.**

Use rolling, canary, or blue/green depending on architecture. Never update all instances simultaneously if serving capacity must be maintained. Database migrations must be backward-compatible with the application version running during rollout.

**Step 8 — Post-deployment verification.**

Run health checks, smoke tests, and inspect metrics/error rates. If checks fail, mark the deployment failed and execute the rollback runbook.

**Step 9 — Record the deployment.**

Log commit, tag, pipeline ID, artifact/image digest, timestamp, operator, approvals, and health check outcome. Never include credentials or tokens in records.

**Step 10 — Release the lock.**

When the job finishes, the resource group releases so the next queued deployment job can run. If scripts acquire external locks outside GitLab, always release them on failure paths and configure a TTL/lease to reclaim orphaned locks.

## 9. Controlled Rollback

Rollbacks also mutate production, so they require the same protected environment, deploy permissions, resource locks, and audit trails as normal deployments.

Rollback principles:

- Use the artifact or image digest of a known-good prior release.
- Never rebuild old source with the current toolchain and treat it as the same binary.
- Verify the prior release remains compatible with the current schema/database.
- Share `resource_group: production` so rollbacks cannot execute concurrently with deployments.
- Record the reason, triggering user, target version, and outcome.
- Run health checks after rolling back and confirm traffic recovers.

If using a dedicated rollback job, it must declare the same environment and resource group:

~~~yaml
rollback_production:
  stage: deploy
  image: registry.example.com/ci/deploy-toolbox:1.8
  needs:
    - job: deploy_production
      artifacts: false
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/'
      when: manual
      allow_failure: true
    - when: never
  environment:
    name: production
    deployment_tier: production
  resource_group: production
  interruptible: false
  id_tokens:
    PROD_OIDC_TOKEN:
      aud: https://vault.example.com
  script:
    - ./ci/validate-rollback-target.sh
    - ./ci/rollback-production.sh
    - ./ci/smoke-test.sh "$PRODUCTION_URL"
~~~

This job is optional, so `allow_failure: true` avoids blocking the pipeline when no rollback is needed. The protected environment still enforces deploy permissions and approval policies. Scripts must retrieve the rollback target from verified release records rather than trusting arbitrary values entered manually.

`needs: deploy_production` in this example makes the rollback job available only after `deploy_production` succeeds. If a deployment fails mid-way and immediate recovery is required, execute an incident runbook or a dedicated rollback pipeline with the same protected environment, approvals, OIDC, and resource lock; never bypass controls to run an unaudited emergency script.

Application rollbacks do not automatically reverse database migrations. Prefer expand/contract migrations: add compatible schema first, deploy new code, shift traffic, and remove old schema only after a stabilization window. If a migration is destructive, maintain a separate recovery plan and verified backups.

## 10. Controlling Shared Resources Outside GitLab

Resource groups lock jobs only within a single project. If production is updated by multiple projects or external CI systems, locking must occur on the target system.

For instance, suppose three applications share the `customer-prod` database. Each project has its own `production-db` resource group, so three migration jobs could still run concurrently. A central deployment controller or migration service can serialize requests, lock per database, and record active schema revisions.

For shared resources, identify:

| Resource | Concurrency Risk | Recommended Control |
|---|---|---|
| Database schema | Two conflicting migrations | Database-level lock, migration ledger |
| Kubernetes namespace | Two releases mutating manifests concurrently | Central deployment controller or namespace lock |
| Terraform state | Two applies racing on state writes | Backend state locking |
| Shared load balancer | Two jobs overwriting routing rules | Lock or versioned update API |
| Package/release channel | Mutable tags overwritten | Immutable versions, digests, and registry policies |
| Production config | Out-of-band changes | Change controller, audit, and compare-and-swap |

Never hold locks during build or test stages. Acquire locks immediately before mutating resources and hold them only as long as necessary. Locks should carry an owner, lease/TTL, and pipeline/job metadata so administrators can intervene if a runner disconnects.

## 11. Common Issues and Resolutions

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Production job does not appear | Tag fails `rules` match or hit `when: never` | Check tag format, pipeline source, and rules evaluation |
| Job appears but cannot be started | Manual job blocked or user lacks permission | Check protected environment and deploy permissions |
| Approved yet job still waits | Approvals do not auto-run manual jobs | Authorized operator must click Run after approval |
| Deployment permanently blocked | Required approvals exceed available approvers | Fix approval rules and inspect group memberships |
| Job misses protected variable | Ref is unprotected or environment scope mismatches | Check protected tag/branch and environment scope |
| OIDC rejected | `aud`, `sub`, or project/ref/environment claims mismatch | Compare token claims against trust policy |
| Job waits long on resource group | Another deployment holds the lock | Check the lock-holding job and process mode |
| Stale release deploys after newer release | Older job still queued; resource group only serializes | Add freshness guards, idempotent deploys, and stale-job cancellation |
| Two projects migrate database simultaneously | Resource groups are not shared across projects | Use a central lock or migration controller |
| Job cannot download artifact | Artifact expired or `needs` omitted artifacts | Check `expire_in`, `needs:artifacts`, and access permissions |
| Smoke test fails | Incomplete deployment or unhealthy service | Halt rollout, gather logs/metrics, and roll back per runbook |
| Rollback fails | Old artifact missing or schema became incompatible | Maintain immutable release stores and database recovery plans |

## 12. Hands-On Exercise: Adding a Production Gate to a Test Project

Perform this exercise in a test project or non-production application using test credentials and isolated environments.

**Step 1 — Prepare the existing pipeline.**

Identify lint, unit test, build, integration test, and staging deploy jobs. Confirm build artifacts can be downloaded by downstream jobs.

**Step 2 — Generate a release manifest.**

Record commit SHA, pipeline ID, release tag, and artifact checksums. Verify the manifest is created inside the build job and uploaded with the artifacts.

**Step 3 — Create a test release tag.**

Protect the `v*` tag pattern and restrict creation to the release group. Tag a merged commit and confirm the pipeline executes properly.

**Step 4 — Add the production job.**

Declare `environment: production`, `deployment_tier: production`, `when: manual` under `rules`, `allow_failure: false`, `needs` downloading build artifacts, and `resource_group: production`.

**Step 5 — Protect the environment.**

Protect the `production` environment, restrict Allowed to deploy, and configure approval rules. Verify tag creators, approvers, and operators hold distinct permissions per policy.

**Step 6 — Configure OIDC.**

Declare `id_tokens` with your test Vault/cloud audience. Configure trust policies restricting project ID, protected ref, tag pattern, and environment tier. Avoid static cloud keys in project variables whenever OIDC is viable.

**Step 7 — Configure the resource group.**

Verify the `production` resource group exists and choose a process mode. If choosing `newest_ready_first`, ensure deploys are idempotent and guarded for freshness. Document that resource groups do not lock other projects.

**Step 8 — Test with an unprivileged account.**

Verify unauthorized users cannot trigger the production job. Verify pipelines on regular branches or unprotected tags never receive production credentials.

**Step 9 — Run approvals and deployment.**

Have designated approvers approve the deployment, then have an operator run the manual job. Verify OIDC issues short-lived credentials and scripts never print tokens.

**Step 10 — Test concurrency.**

Trigger two release pipelines back-to-back. Confirm both deployment jobs do not run concurrently. Verify ordering follows the process mode and freshness guards reject stale releases if applicable.

**Step 11 — Test rollback.**

Deploy a test version, then roll back to the previous digest. Confirm the rollback uses the same protected environment and resource group and logs a deployment record.

**Step 12 — Write the runbook.**

Document who can create release tags, approvers, operators, OIDC audience, trust policy claims, resource group, external locks (if any), health checks, and rollback procedures.

### Completion Criteria

- MR/branch pipelines still run lint, tests, and builds as before.
- Staging deploys only from the default branch.
- Production job appears only for release tags matching the pattern.
- Protected environment restricts who can deploy.
- Approval rules block deployment until satisfied.
- After approval, an operator must still run the manual job.
- Job uses the built/tested artifact with manifest and checksums.
- OIDC issues short-lived credentials matching audience and claims.
- Two deployments in the same project never run concurrently.
- Stale jobs cannot overwrite newer releases.
- Smoke tests and deployment records complete.
- Rollback uses a known-good artifact/digest with an audit trail.

## 13. Self-Check Questions

1. Why do `rules` conditions not replace protected tags and protected environments?
2. Which user actions do protected environments control?
3. How do deployment approvals differ from manual jobs?
4. Why is an operator still required to click Run after approvals are satisfied?
5. Why should protected variables not be the sole mechanism granting cloud permissions?
6. How do OIDC `aud` and project/ref/environment claims constrain trust?
7. Why must the production job receive artifacts directly from the build job?
8. What problem does `resource_group` solve when two pipelines deploy together?
9. Why cannot resource groups in two separate projects lock the same database?
10. Why does `newest_ready_first` require idempotent deployments and freshness guards?
11. When should you use immutable packages/image digests instead of job artifacts?
12. Why does rolling back an application not equate to rolling back a database schema?

## 14. Operational Principles

Release only from protected refs using verified artifacts. Separate release creators, approvers, and deployers per policy. Use protected environments to enforce deploy permissions, approval rules for separation of duties, and manual jobs as explicit execution triggers.

Issue short-lived credentials tied to job identity via OIDC; restrict audience, project, ref, and environment claims. Never embed long-lived secrets or admin tokens in YAML, and never log tokens.

Use resource groups to serialize deployments within a project; use external locks or deployment controllers when multiple projects modify a shared resource. Enforce freshness checks, keep artifacts/images immutable, write audit records, and maintain schema-compatible rollbacks. Every step requires clear ownership and verification evidence.

## 15. Conclusion

Production deployments require control over source code, human permissions, job identity, and mutated resources. Protected refs define trusted releases; protected environments and approvals restrict who can approve and deploy; OIDC issues short-lived credentials; `resource_group` serializes deployments within a project. Freshness guards and system-level locks handle stale releases and cross-project resource contention.

When a pipeline deploys the exact verified artifact, verifies health, and records provenance, the production step becomes repeatable, auditable, and safely reversible.

## References

- [GitLab Docs: Protected environments](https://docs.gitlab.com/ci/environments/protected_environments/)
- [GitLab Docs: Deployment approvals](https://docs.gitlab.com/ci/environments/deployment_approvals/)
- [GitLab Docs: Control how jobs run](https://docs.gitlab.com/ci/jobs/job_control/)
- [GitLab Docs: Resource groups](https://docs.gitlab.com/ci/resource_groups/)
- [GitLab Docs: OIDC ID token authentication](https://docs.gitlab.com/ci/secrets/id_token_authentication/)
- [GitLab Docs: Connect to cloud services](https://docs.gitlab.com/ci/cloud_services/)
- [GitLab Docs: Job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/)
- [GitLab Docs: CI/CD YAML syntax](https://docs.gitlab.com/ci/yaml/)
