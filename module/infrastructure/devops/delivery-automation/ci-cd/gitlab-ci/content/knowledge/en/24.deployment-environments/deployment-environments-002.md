# Static and dynamic environment names

In GitLab CI/CD, a job can declare the environment it deploys to. The environment name helps GitLab record deployment history, status, URL, and links to related jobs. When every release goes to a fixed environment such as `staging` or `production`, we use a static environment name. When each merge request or branch needs its own preview environment, we use a dynamic environment name generated from CI/CD variables.

This lesson belongs to the **Deployment Environments** chapter of the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module. The module teaches how to design GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also need to know how to manage artifacts, caches, secrets, merge requests, and release environments to automate software delivery safely. This lesson focuses on naming static and dynamic environments, choosing stable identifiers, attaching URLs, and managing the lifecycle of preview environments.

## Objectives

After this lesson, you can:

- Explain the role of environments in GitLab CI/CD.
- Distinguish between static environments and dynamic environments.
- Declare `environment:name`, `url`, and `deployment_tier`.
- Use predefined variables to generate environment names per branch or merge request.
- Choose stable names, avoiding collisions caused by slugs and multiple concurrent pipelines.
- Create review apps and update URLs using dotenv reports.
- Configure environment stop jobs with `on_stop` and `action: stop`.
- Automatically clean up dynamic environments with `auto_stop_in` and control access permissions.

## 1. What is an Environment in GitLab?

An Environment is a record in GitLab representing a place where an application is deployed, such as development, testing, staging, or production. A job declares `environment` so GitLab associates the run with that environment and records deployment information.

Simple example:

```yaml
deploy_staging:
  stage: deploy
  script:
    - ./ci/deploy-staging.sh
  environment:
    name: staging
    url: https://staging.example.com
```

When the job runs, GitLab records a deployment to the `staging` environment. Users can view deployment history and open the declared URL from the Environments UI.

An Environment is a management object in GitLab; declaring an environment name does not automatically create servers, Kubernetes namespaces, databases, or cloud resources. The script or deployment tool inside the job is what creates/updates the actual infrastructure. GitLab stores the relationship between the job, commit, and environment to track that activity.

## 2. Static environments

Static environments have fixed names that are reused across multiple pipelines and multiple deployments. Common names include:

- `development`
- `testing`
- `staging`
- `production`

Example:

```yaml
stages:
  - deploy

deploy_staging:
  stage: deploy
  script:
    - ./ci/deploy.sh staging
  environment:
    name: staging
    url: https://staging.example.com
    deployment_tier: staging
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'

deploy_production:
  stage: deploy
  script:
    - ./ci/deploy.sh production
  environment:
    name: production
    url: https://app.example.com
    deployment_tier: production
  rules:
    - if: '$CI_COMMIT_TAG'
      when: manual
      allow_failure: false
```

Each time the `deploy_staging` job runs, GitLab continues recording deployments into the same `staging` environment. Similarly, production releases reuse the `production` environment.

Static environments are suitable when:

- There is a shared staging environment for the testing team.
- Production is the product's stable target environment.
- Multiple pipelines releasing to the same environment follow a serialized process.
- Continuous deployment history is needed to see the current version and previous releases.

Static names should be short, meaningful, and consistent across projects. Avoid creating unnecessary variations such as `prod`, `production-env`, or `live` for the same environment because they can create separate environment records.

## 3. Dynamic environments

Dynamic environments have names generated from CI/CD variables when the pipeline runs. Instead of every merge request deploying into `staging`, each MR can have its own review app so contributors, testers, and reviewers can verify changes independently.

Example of naming an environment by source branch:

```yaml
deploy_review:
  stage: deploy
  script:
    - ./ci/deploy-review.sh
  environment:
    name: review/$CI_COMMIT_REF_SLUG
    url: https://$CI_COMMIT_REF_SLUG.review.example.com
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
```

If the source branch is `feature/new-checkout`, GitLab creates an environment named similarly to `review/feature-new-checkout`. The slug value is normalized to be suitable for ref/URL names; it does not necessarily preserve the exact original branch name.

Dynamic environments are suitable for:

- Review apps for each merge request.
- Preview environments per branch.
- Temporary test environments per version or commit.
- Isolated demo environments for each workstream.

A job declaring a dynamic environment name will create or update the corresponding environment when the deployment job executes. If multiple pipelines use the same name, they update the same environment record and can affect the same target infrastructure if the deploy script does not isolate resources.

## 4. Choosing variables to construct environment names

GitLab provides useful predefined variables for naming environments:

| Variable | Represented value | Usage |
| --- | --- | --- |
| `CI_COMMIT_REF_NAME` | Branch or tag name being built | Used when the original ref name is needed, though it may contain `/` characters |
| `CI_COMMIT_REF_SLUG` | Slug-normalized ref name | Suitable as part of an environment name or hostname |
| `CI_MERGE_REQUEST_IID` | Internal ID of the merge request within the project | Identifies a review app by MR |
| `CI_COMMIT_SHORT_SHA` | Short prefix of the commit SHA | Distinguishes previews per commit if each commit truly needs its own environment |
| `CI_PROJECT_PATH_SLUG` | Normalized project path | Useful when the name must represent the project in systems outside GitLab |
| `CI_ENVIRONMENT_NAME` | Environment name of the current job | Used in scripts after the environment is declared |
| `CI_ENVIRONMENT_SLUG` | Slug-normalized environment name | Used for systems requiring short identifiers suitable for hostnames or resource names |
| `CI_ENVIRONMENT_URL` | URL associated with the environment | Used in scripts or logs to reference the configured URL |

### Using the branch slug

```yaml
environment:
  name: review/$CI_COMMIT_REF_SLUG
```

This approach is useful when each branch needs its own preview and every new commit on the same branch updates the same preview.

### Using the merge request IID

```yaml
environment:
  name: review/$CI_MERGE_REQUEST_IID
```

The IID is stable throughout the MR's lifecycle and is usually more suitable if each MR only needs one review app updated after each push. The IID is unique only within a project; GitLab scopes environments by project, so this is usually a sufficient identifier for that project's review apps.

### Combining service name and MR IID

If a project has multiple services or child pipelines creating review environments, add a service component so jobs do not overwrite each other's environment:

```yaml
environment:
  name: review/api/$CI_MERGE_REQUEST_IID
```

For example, the web service can use `review/web/$CI_MERGE_REQUEST_IID`. The same MR can then have separate API and Web previews.

## 5. Choosing stable identifiers and avoiding name collisions

Dynamic environment names are part of deployment identity. If the name changes between pipelines, GitLab can create multiple environment records for the same application and make cleanup difficult.

Key points:

- Use `CI_MERGE_REQUEST_IID` if you want one stable environment across the MR lifecycle.
- Use `CI_COMMIT_REF_SLUG` if the environment is tied to a branch and the branch slug is distinct enough within the project.
- Use `CI_COMMIT_SHORT_SHA` only if you truly want each commit to have its own preview; you will need a policy to clean up old environments.
- Do not use the MR title because titles can change and contain unsuitable characters.
- Do not concatenate the raw branch name into hostnames or resource names without normalization.
- If multiple services deploy together, include the service/component in the name to avoid collisions.
- Do not put tokens, usernames, customer data, or sensitive information in environment names.

`CI_COMMIT_REF_SLUG` and `CI_ENVIRONMENT_SLUG` are normalized values; slugs may be length-limited and different branches can produce the same slug. When uniqueness is required, combine them with the IID or another identifier instead of relying solely on the slug.

## 6. Hierarchical environment names

GitLab supports environment names containing `/` for grouping. For example:

```text
development
staging
production
review/42
review/43
review/api/42
review/web/42
```

Grouping names with a `review/` prefix helps separate preview environments from long-lived environments. A hierarchical structure is also useful when a product has multiple components or deployment regions.

Choose a consistent convention:

| Environment type | Example naming convention |
| --- | --- |
| Shared development | `development` |
| Integration testing | `testing` |
| Pre-release | `staging` |
| Production | `production` |
| Review app per MR | `review/$CI_MERGE_REQUEST_IID` |
| Review app per service and MR | `review/api/$CI_MERGE_REQUEST_IID` |
| Preview per branch | `preview/$CI_COMMIT_REF_SLUG` |

Do not create a separate environment for each job if they deploy to the same actual environment. Names should reflect where the application runs, not CI step names like `build-job-1` or `test-job-2`.

## 7. Classifying environments with `deployment_tier`

`deployment_tier` tells GitLab what type of environment a job is deploying to. Standard commonly used values include `production`, `staging`, `testing`, `development`, and `other`.

Example:

```yaml
deploy_review:
  stage: deploy
  script:
    - ./ci/deploy-review.sh
  environment:
    name: review/$CI_MERGE_REQUEST_IID
    deployment_tier: development
```

Environment name and tier serve two different purposes:

- `name` identifies the specific environment, such as `review/42`.
- `deployment_tier` classifies the environment by role, such as `development`.

Many review environments with different names can still share the `development` tier. Similarly, multiple staging environments in different regions can use the `staging` tier. Do not use the tier as a substitute for the identifier name.

## 8. Attaching a URL to an environment

The `environment:url` attribute stores an address that can be opened from the GitLab UI. For static environments, the URL is usually fixed:

```yaml
deploy_staging:
  script:
    - ./ci/deploy-staging.sh
  environment:
    name: staging
    url: https://staging.example.com
```

For dynamic environments, the URL can be generated during deployment. If the hostname depends on resources just created by the script, use a dotenv report to update the URL after the job finishes.

Example:

```yaml
deploy_review:
  stage: deploy
  script:
    - ./ci/deploy-review.sh
    - ./ci/get-review-url.sh > review-url.txt
    - printf 'DYNAMIC_ENVIRONMENT_URL=%s\n' "$(cat review-url.txt)" > deploy.env
  artifacts:
    reports:
      dotenv: deploy.env
  environment:
    name: review/$CI_MERGE_REQUEST_IID
    url: $DYNAMIC_ENVIRONMENT_URL
    deployment_tier: development
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
```

GitLab reads the variable from the dotenv report after the job completes and updates the environment's URL. `environment:name` must be determined when GitLab creates the pipeline; you cannot rely on a variable created only inside the script to rename that job's own environment.

The URL value must be a valid URL and should not contain credentials. Do not put tokens into query strings or URLs because the address can appear in the UI and logs.

## 9. Creating review apps with dynamic environments

A review app is a temporary application instance dedicated to a merge request or branch. Each time a contributor pushes a new commit, the pipeline can update the existing review app so reviewers see the latest changes.

Example deploying by MR IID:

```yaml
stages:
  - build
  - deploy

build_review:
  stage: build
  script:
    - ./ci/build-review.sh
  artifacts:
    paths:
      - dist/
    expire_in: 3 days
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

deploy_review:
  stage: deploy
  needs:
    - job: build_review
      artifacts: true
  script:
    - ./ci/deploy-review.sh "dist/" "$CI_MERGE_REQUEST_IID"
  environment:
    name: review/$CI_MERGE_REQUEST_IID
    url: https://mr-$CI_MERGE_REQUEST_IID.review.example.com
    deployment_tier: development
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
```

When MR `42` is updated multiple times, subsequent pipelines reuse the `review/42` environment and update the corresponding review app. This avoids creating a new environment for every commit.

In real environments, the deploy script must use the same identifier convention as the environment name. For example, a Kubernetes namespace or cloud resource might be labeled `mr-42`. If the name in GitLab is `review/42` while the script creates namespace `review-<branch>`, ensure there is a clear mapping so stop/cleanup finds the right resource.

## 10. Stopping dynamic environments with `on_stop`

Review apps usually need to be cleaned up when an MR closes or when a user explicitly stops the environment. Declare `on_stop` on the deploy job to link it to the job responsible for stopping the environment.

Example:

```yaml
deploy_review:
  stage: deploy
  script:
    - ./ci/deploy-review.sh "$CI_MERGE_REQUEST_IID"
  environment:
    name: review/$CI_MERGE_REQUEST_IID
    url: https://mr-$CI_MERGE_REQUEST_IID.review.example.com
    on_stop: stop_review
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

stop_review:
  stage: deploy
  script:
    - ./ci/stop-review.sh "$CI_MERGE_REQUEST_IID"
  environment:
    name: review/$CI_MERGE_REQUEST_IID
    action: stop
  when: manual
  allow_failure: true
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
```

Items that must match:

- `on_stop: stop_review` references the exact name of the environment stop job.
- The stop job declares the same `environment:name` as the deploy job.
- `action: stop` marks the job as an environment stop action.
- The stop job must be created in the pipeline that has the corresponding deploy job; therefore, the rules of both jobs must be compatible.
- The stop job must be in the same stage or a later stage than the deploy job so GitLab can execute it within the pipeline flow.

`when: manual` allows authorized users to stop the review app from the UI. `allow_failure: true` prevents the manual stop step from blocking the deployment pipeline. For mandatory cleanup policies, choose an appropriate job status and workflow instead of leaving cleanup optional by default.

The stop job must actually delete or shut down the resources created by the deploy script. `action: stop` updates the environment state in GitLab; it does not automatically delete namespaces, VMs, DNS records, or cloud resources.

## 11. Automatically stopping dynamic environments with `auto_stop_in`

`auto_stop_in` sets a lifetime before GitLab automatically requests stopping the environment. This helps prevent forgotten review apps from continuing to consume resources.

Example:

```yaml
deploy_review:
  stage: deploy
  script:
    - ./ci/deploy-review.sh "$CI_MERGE_REQUEST_IID"
  environment:
    name: review/$CI_MERGE_REQUEST_IID
    url: https://mr-$CI_MERGE_REQUEST_IID.review.example.com
    on_stop: stop_review
    auto_stop_in: 3 days
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

stop_review:
  stage: deploy
  script:
    - ./ci/stop-review.sh "$CI_MERGE_REQUEST_IID"
  environment:
    name: review/$CI_MERGE_REQUEST_IID
    action: stop
  when: manual
  allow_failure: true
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
```

After the configured duration, GitLab performs the auto-stop action according to the `on_stop` link. The stop job must exist in the appropriate pipeline and the script must clean up actual resources. Verify auto-stop behavior on the GitLab version in use, especially when the stop job is excluded from the pipeline by `rules` or when the original pipeline has been deleted/is no longer available.

When the environment is redeployed, the auto-stop deadline can be recalculated based on the new deployment and current configuration. As a result, actively updated review apps remain alive; inactive MRs are cleaned up after the chosen duration.

## 12. Stopping environments when merging or closing an MR

Review apps typically have a lifecycle tied to a merge request. When the MR is merged or closed, the team should stop the corresponding environment to free resources.

This can be done in several ways:

- Users click Stop on the Environments page or run the manual stop job.
- Configure `on_stop` so GitLab knows which job stops the environment.
- Use `auto_stop_in` as a maximum lifetime for temporary environments.
- Combine with organizational webhook/automation workflows to invoke cleanup when an MR closes, if tighter lifecycle control is required.

Do not assume that simply declaring `on_stop` automatically deletes infrastructure the moment an MR closes in all configurations. Check GitLab's auto-stop settings, the presence of the stop job in the pipeline, and how the project handles merged/closed MRs. External cleanup mechanisms should be idempotent and retryable if the first cleanup attempt fails.

## 13. Distinguishing environment name, URL, and actual infrastructure

These three concepts are related but not identical:

| Component | Role | Example |
| --- | --- | --- |
| Environment name | Identifies the deployment record in GitLab | `review/42` |
| Environment URL | Address for users to open the application | `https://mr-42.review.example.com` |
| Infrastructure resource | Where the application actually runs | Kubernetes namespace `mr-42`, preview app, or VM |

You can change the URL without changing the environment name; you can keep the environment name stable while the script updates the image/version inside a namespace. Make sure deploy, stop, and monitoring scripts use the same identifier mapping.

GitLab does not verify that the URL points to a healthy application. If verification is needed, add a health check job or post-deploy monitoring. The environment URL is simply a stored and displayed link.

## 14. Environment scope and access permissions

Environment names can also be used as the scope for applying CI/CD variables. For example, variable `STAGING_API_TOKEN` has environment scope `staging`, while variables for review apps have scope `review/*` if the instance supports matching patterns.

Principles:

- Only supply credentials to the exact environment that needs them.
- Use protected variables for production environments and protect release branches/tags.
- Do not grant production tokens to jobs deploying review apps.
- Set scopes to match the environment naming convention; renaming an environment can prevent variables from being supplied as expected.
- Verify that the job receives the right variable without printing its value to logs.

Protected environments can restrict who is allowed to deploy to production. This is independent of whether the environment has a static or dynamic name. A name like `production` is not automatically protected if the project has not configured a protected environment and deployment permissions.

## 15. Comparing static and dynamic environments

| Criterion | Static environment | Dynamic environment |
| --- | --- | --- |
| Name | Fixed such as `staging`, `production` | Generated from branch, MR IID, or other identifiers |
| Count | Usually few and long-lived | Can be many, changing with MRs/branches |
| History | Multiple consecutive deployments under one environment | Each preview has its own history |
| Infrastructure | Usually uses stable/shared resources | Usually creates dedicated temporary namespaces or instances |
| Lifecycle | Long-term management aligned with product operations | Needs stop/auto-stop/cleanup |
| Permissions | Clear protected environment rules can be applied | Usually requires scoping by project/MR and credential scoping |
| Examples | `staging`, `production` | `review/42`, `preview/feature-new-api` |

A project can use both: staging/production are static environments, while each MR gets a dynamic review environment.

## 16. Common mistakes when naming environments

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Multiple nearly identical environments appear | Multiple naming conventions used for the same target | Standardize `environment:name` and migrate old jobs |
| Two MRs update the same review app | Name relies only on colliding branch slugs or uses a fixed name | Use MR IID and add a service prefix when needed |
| Environment URL is empty | URL depends on a value only known after deploy without using a dotenv report | Export the URL variable via a dotenv artifact and declare `environment:url` |
| Stop job does not stop the right environment | Stop job's `environment:name` differs from the deploy job | Use the same name expression and the same resource ID convention |
| Environment does not auto-stop | Missing `on_stop`, stop job does not exist, or excluded by rules | Check `on_stop` link, rules, and `auto_stop_in` |
| Cloud resources still exist after environment is stopped | Stop job only updates GitLab status; script does not delete infrastructure | Add cleanup commands and verify actual results |
| CI/CD variable is not provided | Environment scope does not match the new name | Check scope and environment naming convention |
| Slug/hostname collision | Slug was normalized or truncated | Add IID or another unique identifier |
| Production deploy is unrestricted | Protected environment/branch not configured | Configure deploy permissions and protected refs in the project |

## 17. Process for designing naming and lifecycle

When designing environments for a project, follow this sequence:

1. List the actual deployment targets: development, testing, staging, production, and preview.
2. Choose static names for shared environments and dynamic names for environments isolated per MR/branch.
3. Choose stable identifiers: MR IID for review apps or branch slug for branch-based previews.
4. Add service/component to the name if multiple applications can create environments in parallel.
5. Declare `deployment_tier` to classify the environment role.
6. Declare a fixed URL or generate a dynamic URL via a dotenv report.
7. For temporary environments, declare `on_stop`, `action: stop`, and `auto_stop_in`.
8. Ensure the stop job uses the same environment name and is created by matching rules.
9. Check environment scope, protected environments, and credential access permissions.
10. Test deploy, update, manual stop, and auto-stop in a sandbox project.
11. Confirm that both the GitLab environment record and actual infrastructure are cleaned up properly.

## Completion checklist

- [ ] Can explain that an environment is a record tracking deployments in GitLab.
- [ ] Can distinguish static environment names from dynamic environment names.
- [ ] Can declare `environment:name`, `url`, and `deployment_tier`.
- [ ] Can choose `CI_COMMIT_REF_SLUG` or `CI_MERGE_REQUEST_IID` appropriately.
- [ ] Can avoid name collisions when multiple MRs or services exist.
- [ ] Can use dotenv reports to update URLs generated during deployment.
- [ ] Can link stop jobs with `on_stop` and `environment:action: stop`.
- [ ] Can configure `auto_stop_in` to limit review app lifetimes.
- [ ] Can distinguish GitLab marking an environment stopped from the script cleaning up actual infrastructure.
- [ ] Can verify environment scope, protected environments, and deploy permissions.

When you choose stable names for shared environments and dynamic names with clear identifiers for review apps, GitLab can track each deployment more accurately while helping the team update and clean up temporary environments according to the lifecycle of each change.
