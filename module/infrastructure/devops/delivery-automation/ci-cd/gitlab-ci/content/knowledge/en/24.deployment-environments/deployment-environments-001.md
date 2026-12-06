# `environment`: linking a job to an environment and application URL

This lesson belongs to the **Deployment Environments** chapter of the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module. The module guides hands-on practice in designing GitLab CI/CD pipelines using `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate the software delivery process safely.

In GitLab CI/CD, a job can deploy an application to staging, production, or a temporary review environment. The `environment` declaration links that job to a named environment in GitLab. The `url` attribute attaches the application address so users can open it directly from the environment or deployment page. As a result, the pipeline clearly shows which version is deployed where, who performed it, what the deployment status is, and at which address the application can be accessed.

After this lesson, learners can declare an environment with `environment:name`, attach a URL with `environment:url`, classify deployments with `deployment_tier`, create dynamic review environments, update URLs after provisioning, configure environment stop jobs with `on_stop` and `auto_stop_in`, and manage appropriate permissions and deployment ordering.

## 1. What does an Environment mean in GitLab?

An Environment is a GitLab object used to track where an application is deployed. An environment can represent a persistent environment such as `staging` or `production`, or a temporary environment created specifically for a branch/merge request such as `review/feature-search`.

When a job declares `environment`, GitLab can link the job to the environment and record a deployment according to the configured action. The Environments page in the project lets you view declared environments, recent deployments, and links to the application if a URL is provided.

Example of a staging deploy job:

```yaml
deploy-staging:
  stage: deploy
  script:
    - ./scripts/deploy.sh staging
  environment:
    name: staging
    url: https://staging.example.com
    deployment_tier: staging
```

In the example:

- `name: staging` identifies the environment the job deploys to.
- `url` is the application address after deployment; GitLab can display a link to open the application.
- `deployment_tier: staging` classifies the environment by its role.
- Because `action` is not declared, the job uses the default `start` behavior, meaning the deployment job starts a deployment for the environment.

```mermaid
flowchart TD
    A[Pipeline creates deploy job] --> B[environment:name]
    B --> C[Job deploys application]
    C --> D[GitLab records deployment]
    C --> E[environment:url]
    E --> F[Link to open application]
    C --> G[Dotenv report if URL is dynamic]
    G --> E
```

Environment names should be stable and operationally meaningful. Using the same `staging` name for deployments to the same staging environment helps GitLab group history under one environment. If each branch has its own environment, use dynamic names so they do not overwrite each other's state.

## 2. `environment:name`: identifying the deployment target

`environment:name` is the name of the environment managed by the job. It can be declared as a fixed name or generated from CI/CD variables.

### Persistent environments

```yaml
deploy-production:
  stage: deploy
  script:
    - ./scripts/deploy.sh production
  environment:
    name: production
    url: https://app.example.com
    deployment_tier: production
```

Every run of this job is linked to the `production` environment. GitLab can record consecutive deployments for the same environment, making it easy to view the history of deployed versions.

### Environments per branch or merge request

```yaml
deploy-review:
  stage: deploy
  script:
    - ./scripts/deploy-review.sh
  environment:
    name: review/$CI_COMMIT_REF_SLUG
    url: https://$CI_COMMIT_REF_SLUG.review.example.com
    deployment_tier: testing
```

`CI_COMMIT_REF_SLUG` generates a safe name segment from the branch/ref, commonly used to build environment names and hostnames. For example, branch `feature/search-page` can create environment `review/feature-search-page` and the corresponding URL. Make sure hostname rules and the deployment platform accept the generated slug value.

### Choosing appropriate identifiers

| Goal | Suggested environment name | Reason |
| --- | --- | --- |
| Shared integration environment | `staging` | Multiple deployments update the same environment |
| Production environment | `production` | Stable name, easy to apply permissions and approvals |
| Review app per branch | `review/$CI_COMMIT_REF_SLUG` | Each branch has its own separate environment |
| Review app per merge request | `review/$CI_MERGE_REQUEST_IID` | Easy to tie the environment to the MR number and clean up by MR |
| Test environment per pipeline | `test/$CI_PIPELINE_ID` | Each pipeline has an independent environment |

Do not generate random environment names if the goal is long-term tracking of a persistent environment. Conversely, do not use a single shared `review` name for all merge requests if applications need to run concurrently; they can overwrite each other's deployments and URLs.

## 3. `environment:url`: attaching the application address

`environment:url` provides the URL of the deployed application. GitLab can display this link on the environment page or deployment details, helping developers, reviewers, and QA open the application without hunting for the URL in logs.

The URL can be a static value:

```yaml
deploy-staging:
  stage: deploy
  script:
    - ./scripts/deploy.sh staging
  environment:
    name: staging
    url: https://staging.example.com
```

Or generated from variables:

```yaml
deploy-review:
  stage: deploy
  script:
    - ./scripts/deploy-review.sh
  environment:
    name: review/$CI_COMMIT_REF_SLUG
    url: https://$CI_COMMIT_REF_SLUG.review.example.com
```

When the URL depends on a hostname allocated by the platform, do not guess the URL from the branch name. Retrieve the actual address from the provisioning command or deployment API and then update the environment using a dotenv report.

### URL and environment name are two separate pieces of information

- `environment:name` is the environment identifier in GitLab.
- `environment:url` is the address users visit to access the application.

Two different environments can point to different URLs; a persistent environment can keep the same name while its URL is updated after each deployment. Do not use a URL as an environment name or vice versa.

The URL should be an address reachable from the network of the intended users. If the application can only be opened over a VPN or internal network, document that in operational procedures; having GitLab display a URL does not automatically make the application public.

## 4. Dynamic URLs generated after deployment

Many platforms allocate a URL only after creating the application, namespace, or review environment. GitLab supports updating `environment:url` from a variable exported in the deploy job's dotenv report.

Example of a deploy job generating the actual hostname:

```yaml
deploy-review:
  stage: deploy
  script:
    - DYNAMIC_ENVIRONMENT_URL="$(./scripts/deploy-review.sh)"
    - test -n "$DYNAMIC_ENVIRONMENT_URL"
    - printf 'DYNAMIC_ENVIRONMENT_URL=%s\n' "$DYNAMIC_ENVIRONMENT_URL" > deploy.env
  artifacts:
    reports:
      dotenv: deploy.env
  environment:
    name: review/$CI_COMMIT_REF_SLUG
    url: $DYNAMIC_ENVIRONMENT_URL
    deployment_tier: testing
```

In the example, the deploy script returns the provisioned URL. The job writes the URL to `deploy.env` in dotenv format, then declares the file under `artifacts:reports:dotenv`. GitLab reads the variable from the report and updates the environment's URL after the job finishes.

### Dotenv format must be valid

The dotenv file must follow `KEY=value`, one variable per line:

```text
DYNAMIC_ENVIRONMENT_URL=https://review-1234.example.net
```

Do not write `export KEY=value`, and do not use multi-line shell syntax or command substitution inside the dotenv file. The URL value should be validated before writing. Do not put tokens, passwords, or sensitive data into a dotenv report because reports are stored as artifacts and can be accessed by downstream jobs.

### Dotenv variables have specific availability timing

Variables produced by a dotenv report are only available after the producer job finishes and GitLab processes the artifact report. Therefore, they are suitable for updating a dynamic environment URL after deployment or passing data to downstream jobs. Do not rely on this variable in `rules` or to decide whether to create the producer job itself before it runs.

If another job needs the URL, declare appropriate `needs` or `dependencies` relationships to receive the dotenv report. Do not assume variables exported in the deploy job's shell automatically exist in subsequent jobs.

## 5. `deployment_tier`: classifying the environment role

Environment names are chosen by each project, so `test`, `qa`, `preprod`, or `live` can mean different things across teams. `deployment_tier` provides a standardized classification so GitLab understands the environment's role in deployment-related features and reports.

Commonly used tiers:

| Tier | Common meaning | Example environment names |
| --- | --- | --- |
| `production` | Environment serving real users | `production`, `live` |
| `staging` | Production-like environment for pre-release testing | `staging`, `preprod` |
| `testing` | QA, integration, or review environment | `qa`, `review/feature-x` |
| `development` | Development environment | `dev`, `development` |
| `other` | Environment not belonging to the groups above | `sandbox`, `demo` |

For example, a project names its environment `live`, but wants GitLab to classify it as production:

```yaml
deploy-live:
  stage: deploy
  script:
    - ./scripts/deploy.sh live
  environment:
    name: live
    url: https://app.example.com
    deployment_tier: production
```

`deployment_tier` does not replace `environment:name`. The name identifies the environment; the tier describes its role. Choosing the right tier helps deployment data and related reports accurately reflect the actual environment.

## 6. `environment:action`: distinguishing deploy, prepare, and stop

A job can interact with an environment for multiple purposes. `environment:action` tells GitLab what action the job is performing.

| Action | Purpose | Example |
| --- | --- | --- |
| `start` | Starts a deployment to the environment; this is the default action | Deploy the application to staging |
| `prepare` | Prepares the environment without creating a new deployment | Create a namespace, configure services, or prepare data |
| `verify` | Performs post-deployment checks/verification on the environment | Smoke tests or health checks |
| `access` | Records a job accessing the environment | A job operating on or accessing an already deployed environment |
| `stop` | Stops or closes the environment | Delete a review app or temporary namespace |

Example of staging prepare and verify jobs:

```yaml
prepare-staging:
  stage: deploy
  script:
    - ./scripts/prepare-staging.sh
  environment:
    name: staging
    action: prepare

verify-staging:
  stage: verify
  script:
    - ./scripts/smoke-test.sh https://staging.example.com
  environment:
    name: staging
    action: verify
```

`prepare` and `verify` jobs link to the environment to represent supporting activities. When you want to record a new deployment, use the `start` action (or omit `action` to use the default). Do not change a deploy job to `prepare` just to avoid creating a deployment record; choose the action that matches the actual work.

## 7. Creating review environments and linking URLs

Review environments allow reviewers to open a dedicated application instance deployed from a branch or MR. A dynamic environment name lets each MR be tested independently.

Example using a static URL based on the slug:

```yaml
deploy-review:
  stage: deploy
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - ./scripts/deploy-review.sh "$CI_COMMIT_REF_SLUG"
  environment:
    name: review/$CI_MERGE_REQUEST_IID
    url: https://$CI_COMMIT_REF_SLUG.review.example.com
    deployment_tier: testing
    on_stop: stop-review
    auto_stop_in: 1 week
```

In the example, the environment name is based on the MR IID to tie it to a merge request; the URL uses the ref slug. The deployment system must actually create the corresponding hostname. If the hostname is dynamically assigned by the platform, use a dotenv report as shown earlier.

### Review environment stop job

```yaml
stop-review:
  stage: deploy
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      when: manual
      allow_failure: true
  script:
    - ./scripts/stop-review.sh "$CI_MERGE_REQUEST_IID"
  environment:
    name: review/$CI_MERGE_REQUEST_IID
    action: stop
```

`on_stop: stop-review` links the environment to the job responsible for stopping it. The stop job must declare the same environment name and `action: stop`. The `rules` conditions of the stop job should be compatible with the deploy job so GitLab can include the stop action in the appropriate pipeline. `when: manual` allows users to actively stop the review app; `allow_failure: true` prevents an unrun manual job from causing the pipeline to be treated as failed under default configuration.

### `auto_stop_in`: automatically expiring review environments

`auto_stop_in` sets the duration after which the environment is scheduled to stop, such as `1 day`, `1 week`, or `2 hours`:

```yaml
environment:
  name: review/$CI_MERGE_REQUEST_IID
  url: https://review.example.net
  on_stop: stop-review
  auto_stop_in: 1 week
```

When there is a new deployment to the environment, the auto-stop deadline can be refreshed according to the configuration. A stop job still needs to be defined so GitLab knows how to stop the actual resources. If the environment is only marked as stopped without the script deleting workloads, namespaces, or cloud resources, infrastructure costs may still continue to accrue.

## 8. Environment-scoped variables and secrets

GitLab CI/CD variables can be restricted by environment scope. For example, staging credentials are only provided to jobs with the `staging` environment, while production credentials are only provided to the `production` environment.

| Variable | Environment scope | Purpose |
| --- | --- | --- |
| `STAGING_DEPLOY_TOKEN` | `staging` | Deploy to staging |
| `PRODUCTION_DEPLOY_TOKEN` | `production` | Deploy to production |
| `REVIEW_DEPLOY_TOKEN` | `review/*` | Provision review environments |

A job must declare an environment so GitLab can determine the appropriate scope:

```yaml
deploy-staging:
  stage: deploy
  environment:
    name: staging
  script:
    - ./scripts/deploy.sh --token "$STAGING_DEPLOY_TOKEN"
```

Scoping helps reduce the number of jobs that can receive credentials. However, it does not replace `protected` variables, environment deploy permissions, permissions to edit `.gitlab-ci.yml`, or runner controls. Do not grant production tokens to review pipelines just because a job has an environment name.

Environment-scoped variables have certain limitations regarding when they are resolved; do not rely on them to decide `rules` or generate pipeline configuration before the job is bound to an environment. When troubleshooting, only check for the presence of a variable—do not print secret values.

## 9. Limiting concurrent deployments with `resource_group`

Two pipelines can deploy to the same environment at the same time if they run concurrently. `resource_group` helps serialize jobs that share a single resource:

```yaml
deploy-staging:
  stage: deploy
  resource_group: staging
  environment:
    name: staging
    url: https://staging.example.com
  script:
    - ./scripts/deploy.sh staging
```

Jobs with the same `staging` resource group do not run concurrently on that resource. This prevents two deployments from writing to the same environment at once. For production, use a separate resource group such as `production`.

`resource_group` does not by itself guarantee the newest job is always deployed first. If a specific ordering is needed, consider the resource group's process mode and policies for skipping outdated commits. Before deploying, you can check whether the commit/ref is still eligible for release. Combine resource groups with idempotent deployments and a rollback strategy to handle cases where a previous job modified the environment but a later job fails.

## 10. Protecting the production environment

Production typically requires tighter permission controls than staging or review environments. GitLab supports protected environments to restrict who can deploy and can combine them with deployment approvals depending on edition/plan/project configuration.

Some principles:

- Only protected branches/tags or approved release pipelines should have permission to deploy to production.
- Use protected environments to restrict which roles are allowed to deploy.
- Separate production credentials from staging/review credentials.
- Use environment-scoped variables and protected variables with minimal scope.
- Require approvals or a manual gate before deployment if organizational policy demands it.
- Use `resource_group: production` to avoid concurrent deployments.
- Record the version, commit SHA, package/image digest, and the person executing the deployment.
- Do not run production deployments on runners shared with untrusted pipelines if the runner has access to sensitive infrastructure.

Example of a production job with a manual gate:

```yaml
deploy-production:
  stage: deploy
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
  allow_failure: false
  resource_group: production
  environment:
    name: production
    url: https://app.example.com
    deployment_tier: production
  script:
    - ./scripts/deploy-production.sh "$CI_COMMIT_TAG"
```

The job is only added when a protected tag condition matches and requires manual execution. A protected environment can additionally enforce which users are allowed to trigger the deploy. `when: manual` and protected environments address two different layers: one requires a confirmation step, while the other restricts who has permission to perform it.

## 11. Predefined variables related to environments

In a job with an environment, GitLab provides several useful variables so scripts know where they are operating:

| Variable | Meaning |
| --- | --- |
| `CI_ENVIRONMENT_NAME` | Name of the environment attached to the job |
| `CI_ENVIRONMENT_SLUG` | Slugified form of the environment name, useful for hostnames or resource names |
| `CI_ENVIRONMENT_URL` | URL of the environment according to GitLab configuration |
| `CI_ENVIRONMENT_ACTION` | Action of the job on the environment, such as start/stop/prepare |
| `CI_DEPLOY_FREEZE` | Indicates whether the pipeline is within a deploy freeze if the project has deploy freezes configured |

Example of logging non-sensitive metadata:

```yaml
inspect-environment:
  stage: verify
  environment:
    name: staging
    url: https://staging.example.com
    action: verify
  script:
    - echo "Environment: $CI_ENVIRONMENT_NAME"
    - echo "Slug: $CI_ENVIRONMENT_SLUG"
    - echo "URL: $CI_ENVIRONMENT_URL"
    - echo "Action: $CI_ENVIRONMENT_ACTION"
```

Do not use `env` or `printenv` to dump all variables in a job; the environment may contain credentials. Some variables are only present when a job declares an environment or in an appropriate context, so verify available variable names and values before using them in scripts.

## 12. Troubleshooting when an environment or URL does not display properly

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Job succeeds but no environment exists | Job does not declare `environment` or configured action does not create a deployment | Check `environment:name` and `environment:action` |
| Deployment appears under the wrong environment | Dynamic environment name differs from expected or slug variable is empty | Print `CI_ENVIRONMENT_NAME` and inspect variables used in the name |
| No link to open the application | Missing `environment:url`, invalid URL, or dotenv report was not created | Check the URL and `artifacts:reports:dotenv` |
| Dynamic URL remains empty | Deploy script did not output the URL, dotenv file is malformed, or job did not upload the report | Check `deploy.env`, script logs, and artifact report |
| URL shows an old hostname | Job did not update dotenv or the new deployment has not completed yet | Check the latest deployment job and the exported URL value |
| Stop job does not appear | Wrong `on_stop` name, stop job excluded by rules, or mismatched environment name | Check `on_stop` link, rules, and matching environment name |
| Environment does not auto-stop | Missing `auto_stop_in`, invalid stop job, or cleanup script fails | Check expiration duration, stop job, and actual resources on the platform |
| Credentials not provided | Environment scope mismatch or protected variable unavailable on the current ref | Check environment name, scope, and protected ref |
| Two deployments overwrite each other | Missing or misused `resource_group` | Standardize resource groups per environment |
| Job is not allowed to deploy to production | Protected environment, protected ref, or user permissions not satisfied | Check deploy permissions and approval policy |

Investigation procedure:

1. Open the job and confirm an environment is declared.
2. Compare `CI_ENVIRONMENT_NAME`, action, and URL against the expected configuration.
3. If the URL is dynamic, inspect the dotenv file and artifact report of the deploy job.
4. Open the Environments page to view the latest deployment and status.
5. If stop does not work, check `on_stop`, the stop job, and cleanup logs.
6. If secrets are missing, check the environment scope and the protected status of the ref.
7. If deployments contend with each other, check resource groups and execution ordering.

## 13. Sample pipeline: persistent staging and dynamic review app

Comprehensive example:

```yaml
stages:
  - build
  - deploy
  - verify

build-app:
  stage: build
  script:
    - ./scripts/build.sh
  artifacts:
    paths:
      - dist/
    expire_in: 1 day

deploy-staging:
  stage: deploy
  needs:
    - job: build-app
      artifacts: true
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  resource_group: staging
  script:
    - ./scripts/deploy-staging.sh dist/
  environment:
    name: staging
    url: https://staging.example.com
    deployment_tier: staging

deploy-review:
  stage: deploy
  needs:
    - job: build-app
      artifacts: true
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  resource_group: review/$CI_MERGE_REQUEST_IID
  script:
    - DYNAMIC_ENVIRONMENT_URL="$(./scripts/deploy-review.sh dist/)"
    - test -n "$DYNAMIC_ENVIRONMENT_URL"
    - printf 'DYNAMIC_ENVIRONMENT_URL=%s\n' "$DYNAMIC_ENVIRONMENT_URL" > deploy.env
  artifacts:
    reports:
      dotenv: deploy.env
  environment:
    name: review/$CI_MERGE_REQUEST_IID
    url: $DYNAMIC_ENVIRONMENT_URL
    deployment_tier: testing
    on_stop: stop-review
    auto_stop_in: 1 week

stop-review:
  stage: deploy
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      when: manual
      allow_failure: true
  resource_group: review/$CI_MERGE_REQUEST_IID
  script:
    - ./scripts/stop-review.sh "$CI_MERGE_REQUEST_IID"
  environment:
    name: review/$CI_MERGE_REQUEST_IID
    action: stop

verify-staging:
  stage: verify
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  environment:
    name: staging
    action: verify
  script:
    - ./scripts/smoke-test.sh https://staging.example.com
```

This pipeline has a shared staging environment and a dedicated review environment per MR. Staging is updated from the default branch and serialized using a resource group. The review app receives a dynamic URL from the deploy script, passes it via a dotenv report, and has a manual stop job along with a one-week auto-stop duration. `verify-staging` records a verification job on the staging environment without creating a new deployment.

In a real project, verify that stop jobs are included in the pipeline alongside the deploy job with matching rules; ensure scripts return URLs in valid dotenv format; and also implement a platform-level TTL mechanism to clean up resources even if GitLab cannot run the stop job.

## 14. Environment design checklist

- Every deploy job declares the right `environment:name`.
- Environment names are stable for staging/production and unique for concurrent review apps.
- `environment:url` points to the actual application address, not merely a guessed URL.
- Dynamic URLs are passed through a dotenv report and contain no secrets.
- `deployment_tier` accurately reflects the environment role.
- Supporting jobs use `action: prepare`, `verify`, or `access` when appropriate; deploys use the default `start`.
- Review environments have `on_stop`, a stop job with the same environment name, and idempotent cleanup.
- `auto_stop_in` matches the review app lifecycle; actual resources have a TTL/cleanup mechanism.
- Environment-scoped variables and protected variables have minimal scope.
- Production uses protected environments, approvals, and protected refs per policy.
- `resource_group` prevents concurrent deployments to the same environment.
- Logs display only non-sensitive metadata; never dump the entire environment.
- Deployments are tied to a commit, package version, or image digest for traceability.

`environment` connects the pipeline to where the application runs. `name` tells GitLab which environment the job is managing; `url` helps users open the right application; attributes such as tier, action, stop, and auto-stop add operational lifecycle management. When environment names, URLs, permissions, and deployment ordering are configured consistently, GitLab becomes a reliable place to track both the deployment process and the application after deployment.
