# Promoting the Same Product Across Staging and Production

A safe release needs to be tested in an environment close to production before serving real users. With GitLab CI/CD, a pipeline can build the product once, store an artifact with a clear identity, deploy that artifact to staging, run post-deployment checks, and only then allow promotion of the exact same version to production.

The key principle is **build once, deploy to multiple environments**. Staging and production need to receive the exact same tested binary or container image. If rebuilt for each environment, the result may differ because dependencies, build timestamps, environment variables, or tools have changed. When that happens, staging results no longer prove anything about the product actually deployed to production.

This lesson explains how to establish release identity, pass the same artifact across environments, set quality gates, protect production, and prepare a rollback path.

## 1. Distinguishing Build, Deploy, and Release

Three related activities have distinct goals:

| Activity | Goal | Output |
|---|---|---|
| Build/package | Compile code, install locked dependencies, package the application, and generate metadata. | Binary, package, or container image with a defined version. |
| Deploy | Place an already-built artifact onto a specific environment. | A deployment record tied to the environment and deployed version. |
| Release | Decide which version is made available to users and how. | An approved release with recorded version and test evidence. |

GitLab creates a deployment record when a job declares an environment and executes a deployment. GitLab tracks deployment history per environment so the team knows which version is running. A successful deploy does not by itself mean a feature is enabled for all users; systems may use feature flags or percentage rollouts to control when functionality is released.

## 2. Using One Artifact Throughout Promotion

The release flow should maintain a single identity from build time until running in production:

~~~mermaid
flowchart TD
    A["Approved commit"] --> B["Build/package once"]
    B --> C["Store artifact and metadata"]
    C --> D["Test artifact"]
    D --> E["Deploy staging"]
    E --> F["Smoke tests and verification"]
    F --> G["Production approval"]
    G --> H["Deploy same artifact to production"]
    H --> I["Health check and monitoring"]
    I --> J["Keep previous version for rollback"]
~~~

An artifact can be:

- A container image in the GitLab Container Registry.
- A versioned binary or installer in the Generic Package Registry.
- A package in npm, Maven, PyPI, or NuGet format in the Package Registry.
- A job artifact when passing outputs only between jobs within the same pipeline and retention is sufficient.

For container images, tagging with the commit SHA helps trace the build source. However, tags are labels that can be overwritten. When you need to pinpoint exact image content, store and deploy by **digest**, for example:

~~~text
registry.example.com/platform/catalog-api@sha256:8b2f...e91a
~~~

The digest identifies the image content. If staging and production both pull by the same digest, both environments receive the exact same image. Configuration variables and secrets can differ by environment, but should not be baked into the image at build time.

## 3. Choosing Where to Store Artifacts

Not all pipeline outputs should be stored the same way:

| Need | Suitable Storage | Reason |
|---|---|---|
| Pass build output from build job to test/deploy jobs in the same pipeline | Job artifacts | Tied to the pipeline, easy to pass between stages. |
| Store versioned binaries for multiple pipelines or external systems to download | Generic Package Registry or Package Registry | Versioned with a lifecycle independent of the pipeline. |
| Store container images for deployment | Container Registry | Manages images and tags; deploy by digest to pin content. |
| Speed up dependency downloads when rebuildable if lost | Cache | Cache is not a reliable release source. |
| Store test reports, coverage, or SBOMs as reports | Artifacts reports and paths | GitLab can display or parse reports; paths allow downloading evidence. |

Job artifacts are suitable for passing products between jobs in the same pipeline. If production approval may happen several days after staging, artifact expiration must be long enough. For releases that must persist beyond a pipeline or be promoted across multiple pipelines, store the product in a registry with stable versioning. Do not use cache as a release repository because cache can be evicted or replaced.

If using the Container Registry, check cleanup policies so images referenced by active releases are not deleted. If using the Package Registry, enforce immutable versions or appropriate duplicate-package policies.

## 4. Attaching Identity and Evidence to Each Release

Every artifact must be traceable back to the source code and process that created it. A release manifest can record:

| Field | Example | Purpose |
|---|---|---|
| Source commit | a81f...d20c | Identify the source code that was built. |
| Pipeline ID | 84521 | Locate the pipeline and logs that produced the artifact. |
| Artifact reference | catalog-api@sha256:... | Identify the exact binary/image. |
| Version | 2.4.0-rc.3 | Version name for operators. |
| Build time | 2026-12-01T09:30:00Z | Record creation timestamp. |
| Test result | passed | Indicate which test suites completed. |
| SBOM/checksum | Filename and SHA-256 | Support component inventory and integrity verification. |

The manifest can be stored alongside the artifact or in the Package Registry. Do not put secrets, access tokens, or sensitive variable values into the manifest. If generating file checksums, store the checksum alongside the version and re-verify it before deploying.

A release should only be promoted when the artifact and test evidence point to the same source commit and version. Do not use a test report from pipeline A to approve an artifact built by pipeline B.

## 5. Sample Pipeline: Build Once, Staging First, Production Second

The following example uses Docker Buildx to build and push an image once. Build metadata provides the digest; the job writes the image reference by digest into an artifact file. Both staging and production jobs read that file to deploy the same image.

~~~yaml
stages:
  - build
  - verify
  - staging
  - production

build_release_image:
  stage: build
  image: docker:27.5.1-cli
  services:
    - name: docker:27.5.1-dind
      alias: docker
  variables:
    DOCKER_HOST: tcp://docker:2376
    DOCKER_TLS_CERTDIR: "/certs"
  before_script:
    - apk add --no-cache jq
    - printf '%s' "$CI_REGISTRY_PASSWORD" | docker login "$CI_REGISTRY" --username "$CI_REGISTRY_USER" --password-stdin
  script:
    - docker buildx create --name ci-builder --driver docker-container --use
    - docker buildx inspect --bootstrap
    - docker buildx build --push --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" --metadata-file build-metadata.json .
    - IMAGE_DIGEST="$(jq -r '."containerimage.digest"' build-metadata.json)"
    - test -n "$IMAGE_DIGEST"
    - printf '%s@%s\n' "$CI_REGISTRY_IMAGE" "$IMAGE_DIGEST" > image-reference.txt
    - printf 'SOURCE_COMMIT=%s\n' "$CI_COMMIT_SHA" > release.env
    - printf 'IMAGE_REFERENCE=%s@%s\n' "$CI_REGISTRY_IMAGE" "$IMAGE_DIGEST" >> release.env
  artifacts:
    paths:
      - image-reference.txt
      - build-metadata.json
    reports:
      dotenv: release.env
    expire_in: 30 days
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'

test_release_image:
  stage: verify
  image: docker:27.5.1-cli
  services:
    - name: docker:27.5.1-dind
      alias: docker
  variables:
    DOCKER_HOST: tcp://docker:2376
    DOCKER_TLS_CERTDIR: "/certs"
  needs:
    - job: build_release_image
      artifacts: true
  before_script:
    - printf '%s' "$CI_REGISTRY_PASSWORD" | docker login "$CI_REGISTRY" --username "$CI_REGISTRY_USER" --password-stdin
  script:
    - IMAGE_REF="$(cat image-reference.txt)"
    - docker pull "$IMAGE_REF"
    - ./scripts/test-image.sh "$IMAGE_REF"
    - ./scripts/security-check-image.sh "$IMAGE_REF"
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'

deploy_staging:
  stage: staging
  image: alpine:3.22
  needs:
    - job: build_release_image
      artifacts: true
    - job: test_release_image
      artifacts: false
  script:
    - IMAGE_REF="$(cat image-reference.txt)"
    - ./scripts/deploy.sh --environment staging --image "$IMAGE_REF"
    - ./scripts/smoke-test.sh staging
  environment:
    name: staging
    deployment_tier: staging
    url: https://staging.example.com
  resource_group: staging
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'

deploy_production:
  stage: production
  image: alpine:3.22
  needs:
    - job: build_release_image
      artifacts: true
    - job: deploy_staging
      artifacts: false
  script:
    - IMAGE_REF="$(cat image-reference.txt)"
    - ./scripts/deploy.sh --environment production --image "$IMAGE_REF"
    - ./scripts/smoke-test.sh production
  environment:
    name: production
    deployment_tier: production
    url: https://app.example.com
  resource_group: production
  when: manual
  allow_failure: false
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH && $CI_COMMIT_REF_PROTECTED == "true"'
~~~

Commands in **scripts/** represent the project's deployment and testing tools; replace them with the actual commands for your platform. Runners for the two Docker jobs must support Docker-in-Docker and be configured according to your organization's security policy.

Key points in the pipeline:

1. **build_release_image** builds the image once, pushes it to the registry, and records the digest.
2. **test_release_image** pulls the image by digest to test the exact built product.
3. **deploy_staging** reads the same **image-reference.txt** file, deploys staging, and then runs smoke tests.
4. **deploy_production** appears only on the protected default branch, waits for staging to succeed, and requires an authorized person to run the manual job.
5. Both deployment jobs use the same digest. There is no build command in the staging or production jobs.

Job artifacts here have a 30-day expiration to illustrate passing reference files within the same pipeline. If waiting for production approval may take longer, increase the expiration or store the manifest in the Package Registry. Images must be retained in the Container Registry for at least as long as the release support and rollback window.

## 6. Deploying the Same Artifact with Environment-Specific Configuration

Staging and production may need different endpoints, databases, replica counts, or resource limits. These values should be supplied at deploy time rather than packaged into two separate images.

| Configuration | Staging | Production |
|---|---|---|
| Environment name | staging | production |
| API endpoint | Staging URL | Production URL |
| Database | Test database | Production database |
| Replicas/resources | Testing scale | Operational scale |
| Secret | Staging credentials | Production credentials |
| Image | Same digest | Same digest |

Declare CI/CD variables with appropriate environment scopes so each job receives only the configuration meant for its environment. Production secrets should be protected variables and exposed only to protected refs. Do not put secrets in Dockerfiles, image layers, build arguments, manifests, or artifacts.

If using external secrets or cloud workload identity, grant separate permissions per environment. Staging should not use credentials capable of modifying production data. The production deploy job needs only the minimum permissions to update the target resources.

## 7. Using Environments to Track Deployments

The **environment** keyword creates a link between a job and its target environment. Each successful deployment is recorded in the environment's history, allowing operators to see the commit, job, and deployment timestamp.

Example:

~~~yaml
deploy_staging:
  script:
    - ./scripts/deploy.sh staging
  environment:
    name: staging
    deployment_tier: staging
    url: https://staging.example.com
~~~

GitLab supports the deployment tiers **development**, **testing**, **staging**, **production**, and **other**. Declaring **deployment_tier** helps GitLab classify the environment accurately, especially when internal names do not contain familiar keywords like production or staging.

GitLab can track new merge requests introduced between two deployments when the environment has an appropriate name or a staging/production tier. This helps reviewers understand which changes are included in the current release.

## 8. Protecting Production with Permissions and Approvals

A manual job only creates a pause point in the pipeline; it does not itself restrict who can deploy. To protect the production environment, configure a **protected environment**:

1. Open **Settings > CI/CD** in the project.
2. Expand **Protected environments**.
3. Select **Protect an environment** and choose **production**.
4. Configure **Allowed to deploy** for the authorized operations group or roles.
5. If needed, configure approval rules for deployments.

Protected environments restrict who is permitted to deploy to critical environments. This feature is part of GitLab Premium and Ultimate. Updating protected environment settings requires Maintainer or Owner role.

Deployment approvals are also part of Premium and Ultimate. When approval rules are enabled, deployments are blocked until enough approvers have approved. After approval is granted, GitLab does not automatically run the deployment job; an authorized person must still trigger the job. By default, the user who triggered the pipeline cannot self-approve that deployment unless an administrator enables the option allowing it.

Approval decisions should review concrete evidence:

- Pipeline and commit SHA that created the artifact.
- Digest or package version to be deployed.
- Unit/integration/security test results.
- Smoke tests on staging.
- SBOM, checksum, or signature if required by the process.
- Rollback plan and on-call operator.

Do not use manual approval as a substitute for automated testing. Approval is a risk-acceptance decision made after reviewing evidence, not proof that the artifact has been tested.

## 9. Controlling Deployment Order and Timing

Two pipelines may attempt to deploy to the same environment. Without locking, jobs from newer and older pipelines could run concurrently or finish out of order.

Use **resource_group** to serialize operations:

~~~yaml
deploy_production:
  resource_group: production
  environment:
    name: production
  script:
    - ./scripts/deploy.sh production
~~~

All jobs in the same project that can modify production should use the same resource group key. GitLab also has the **Prevent outdated deployment jobs** setting to stop an older deployment job from overwriting a newer deployed version. This setting is especially important when pipelines run in parallel or when long-lived manual deployments exist.

If the organization observes release freeze periods, configure **Deploy freeze** to prevent deployments during the specified window. Release jobs may still be created, but deployments should not proceed past an active freeze window while policy is in effect.

A resource group locks only within the scope of a single project. If multiple projects update the same environment, use a centralized deployment project or an external locking mechanism with shared scope.

## 10. Post-Deployment Checks and Rollout Decisions

Staging success is a necessary condition, but not sufficient to guarantee production safety. After each deployment, verify:

- Health endpoints return the expected status.
- Smoke tests confirm critical workflows operate properly.
- Logs show no new critical errors.
- Error rate, latency, and saturation remain within thresholds.
- Connections to databases, queues, and dependent services are working.
- The running image/digest version matches the release manifest.

For high-risk systems, roll out by instance groups or to a small percentage of users. Feature flags decouple the time code is deployed from the time functionality is enabled. If post-rollout metrics degrade, halt the rollout or turn off the flag before impact spreads.

Do not check only an HTTP 200 on the home page. Smoke tests should exercise representative business flows and verify actual outcomes.

## 11. Preparing Rollback Before Releasing

A rollback means redeploying a known stable version. You must record the image digest or package version of the previous deployment so that exact artifact can be redeployed.

A rollback process should identify:

1. Which current version is failing and the scope of impact.
2. Which previous version was confirmed stable.
3. Whether the old artifact still exists in the registry or release repository.
4. Whether environment configuration and database schemas are compatible with the old version.
5. Who is authorized to execute the rollback and how to verify recovery afterward.

GitLab maintains deployment history and supports rollback actions from **Operate > Environments**. When rolling back a deployment to a specific commit, GitLab creates a new deployment record with its own job ID pointing to the selected commit. The actual deployment procedure must be defined in the deployment job's script.

GitLab runs the deployment jobs during a rollback. If an earlier job generated artifacts needed for deployment, those artifacts may have to be regenerated manually from the pipeline page. For example, if Terraform plan and apply are in separate jobs, rerun the job that creates the appropriate plan before applying.

For container deployments, design scripts to accept a specific image reference so they can roll back to a previous digest. Do not rebuild old source code and assume the newly built image is identical to the previously released image.

### Database Migrations Need a Separate Plan

Rolling back an application does not automatically reverse a database schema change. A migration may have dropped a column or changed data formats that the old version cannot read.

For significant schema changes, prefer the **expand and contract** strategy:

1. Add new columns or structures while keeping the old structures intact.
2. Deploy application code capable of reading/writing compatibly with both forms.
3. Migrate data and verify the results.
4. Remove the old structures only in a later release after no running version depends on them.

Before a release with risky migrations, prepare a backup, verify restore capability, and identify which migrations are reversible. Do not run automatic schema rollback commands without knowing their impact on user data.

## 12. Common Pitfalls

| Symptom | Cause | Resolution |
|---|---|---|
| Staging and production behave differently despite the same commit | Each environment rebuilt the image or package. | Build once, store the digest/version, and deploy that exact artifact. |
| Production cannot find the artifact | Job artifact expired or another pipeline cannot access it. | Use Package/Container Registry for long-lived releases or extend artifact retention. |
| Image tag points to different content | Tag was overwritten by another pipeline. | Store and deploy by digest, protect release tags, and check cleanup policies. |
| Production job appears on untrusted branches | Rules did not restrict to protected refs or protected environment was not configured. | Restrict rules and protect environments/variables/runners. |
| Manual job still lets unauthorized users deploy | Used `when: manual` without protecting the environment. | Configure Allowed to deploy and approval rules. |
| Enough approvals received but deployment does not run | GitLab does not auto-trigger jobs after approval. | An authorized person triggers the deployment job once approvals are met. |
| Old pipeline overwrites newer version | Deployment jobs ran out of order. | Use `resource_group` and enable Prevent outdated deployment jobs. |
| Application rolled back but database errors persist | Schema changed in a way incompatible with the old version. | Use expand-and-contract, backups, and a dedicated migration plan. |
| Rollback lacks required build files | Deployment job depended on artifacts from an earlier job that expired or was not rerun. | Regenerate required artifacts or use versioned packages/images stored in a registry. |
| Health checks are green but users still see errors | Checks are too shallow or do not exercise business flows. | Add smoke tests and monitor error rate/latency by feature. |

## 13. Practice Exercise

In a test project, create a release pipeline for a containerized application:

1. Configure the build job to build the image and push it under the commit SHA.
2. Capture the image digest and write it to a release manifest along with the commit SHA and pipeline ID.
3. Save the manifest as a job artifact; keep the image in the Container Registry.
4. Create a test job that pulls the image by digest, runs tests, and performs security checks.
5. Create a staging deployment job using the digest from the manifest; run smoke tests after deploying.
6. Create a manual production deployment job that runs only on the protected default branch.
7. Configure a protected environment for production and restrict who can deploy.
8. If your GitLab tier supports it, configure approval rules and verify the job runs only after approvals are met and an authorized user triggers it.
9. Confirm staging and production use the same image digest while receiving separate configuration/secrets.
10. Create a new faulty release in the test environment; redeploy the previous digest and inspect the deployment history.
11. Record the commit, pipeline ID, artifact digest, test report, approver, deployment ID, and health check result.

Do not use real production in this exercise. Use two simulated environments or two test namespaces with credentials that have no access to real data.

## 14. Self-Check

- [ ] I can distinguish build, deploy, and release.
- [ ] I can explain the principle of building once and promoting the same artifact.
- [ ] I know when to use job artifacts, the Package Registry, and the Container Registry.
- [ ] I can identify an artifact by version, commit SHA, and digest.
- [ ] I know why image tags do not replace digests when exact content identification is needed.
- [ ] I can pass the same artifact across staging and production without rebuilding.
- [ ] I can provide separate configuration and secrets per environment.
- [ ] I know how to use `environment`, `deployment_tier`, and deployment history.
- [ ] I can distinguish manual jobs, protected environments, and deployment approvals.
- [ ] I can use `resource_group` and Prevent outdated deployment jobs to avoid overlapping or regressive deployments.
- [ ] I have smoke tests, health checks, and rollout stop criteria.
- [ ] I know rollbacks require the old artifact, a deployment script, and a database compatibility plan.

## References

- [GitLab Docs: Deployments](https://docs.gitlab.com/ci/environments/deployments/)
- [GitLab Docs: Deployment safety](https://docs.gitlab.com/ci/environments/deployment_safety/)
- [GitLab Docs: Protected environments](https://docs.gitlab.com/ci/environments/protected_environments/)
- [GitLab Docs: Deployment approvals](https://docs.gitlab.com/ci/environments/deployment_approvals/)
- [GitLab Docs: Job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/)
- [GitLab Docs: Environments](https://docs.gitlab.com/ci/environments/)
