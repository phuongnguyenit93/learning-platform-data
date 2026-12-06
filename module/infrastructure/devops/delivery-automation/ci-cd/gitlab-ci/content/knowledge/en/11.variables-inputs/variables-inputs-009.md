# Passing Runtime-Generated Data via Dotenv Reports

In the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module, learners practice designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deployment. During execution, a job may generate information that is only known after running, such as a build version, image tag, release ID, or review environment URL. Subsequent jobs need to receive these values to continue the workflow.

GitLab supports dotenv reports through `artifacts:reports:dotenv`. A job creates a file consisting of `KEY=VALUE` pairs, and then GitLab parses the file and provides those values as environment variables to eligible downstream jobs. This lesson explains how to create, pass, use, and protect runtime-generated data using dotenv reports.

After this lesson, learners can:

- Explain the role of `artifacts:reports:dotenv` in passing variables generated at runtime.
- Create a dotenv file from a script and declare it in the producer job.
- Configure downstream jobs to receive dotenv reports via stages, `needs`, or `dependencies`.
- Distinguish dotenv reports from YAML variables, CI/CD variables, and standard artifacts.
- Recognize format constraints, availability timing, and variable precedence rules.
- Use runtime-generated data for builds, deployments, and dynamic environment URLs.
- Avoid putting secrets or untrusted data into dotenv reports.

## 1. What problem do dotenv reports solve?

Variables declared in `.gitlab-ci.yml` are generally determined before a job runs. However, some values only emerge after a command completes. For example:

- A build command reads the version from `package.json`.
- A job builds a container image and determines a tag from the commit.
- A deployment script produces the actual URL for a review environment.
- A release job generates a release ID or package name stored in a registry.
- A verification job produces small metadata for later jobs to use as input.

Shell variables created by a job in `script` exist only inside that job's shell process. When the job ends, shell variables do not automatically transfer to other jobs. Dotenv reports provide a structured channel to pass these values within the same pipeline.

For example, a build job can write:

```dotenv
APP_VERSION=2.4.1
IMAGE_TAG=8ac31f2
```

Once GitLab receives the dotenv report, downstream jobs can read `APP_VERSION` and `IMAGE_TAG` as environment variables. Thus, the deploy job uses the exact version and image tag created during the build step.

## 2. Lifecycle of a dotenv report

The process has four stages:

1. **Producer creates data:** the script runs commands, collects generated values, and writes `KEY=VALUE` pairs into a dotenv file.
2. **Job publishes the report:** `artifacts:reports:dotenv` specifies the file GitLab should parse.
3. **GitLab processes the artifact:** when the job finishes, GitLab parses the report file and stores the pipeline variables per the dotenv mechanism.
4. **Consumer receives variables:** downstream jobs configured to receive appropriate artifacts get these variables in their execution environment.

```mermaid
flowchart TD
    A[Producer job starts] --> B[Run build or deploy script]
    B --> C[Create metadata.env file]
    C --> D[artifacts:reports:dotenv]
    D --> E[GitLab parses report]
    E --> F[Downstream job receives env variables]
    F --> G[Continue build, test, or deploy]
```

Dotenv reports are processed after the producer finishes. Therefore, generated variables cannot be used to decide pipeline creation or `rules` evaluated before jobs run. The producer also does not receive variables from its own report within the same `script`; if it needs the value immediately inside the producer job, keep it in a shell variable or read the file back in the usual way.

## 3. Creating a dotenv report in the producer job

The example below reads the application version from `package.json`, gets the short commit SHA, and writes both values to `build.env`:

```yaml
stages:
  - package
  - deploy

build_metadata:
  stage: package
  image: node:22-alpine
  script:
    - APP_VERSION="$(node -p 'require("./package.json").version')"
    - IMAGE_TAG="$CI_COMMIT_SHORT_SHA"
    - printf 'APP_VERSION=%s\nIMAGE_TAG=%s\n' "$APP_VERSION" "$IMAGE_TAG" > build.env
    - cat build.env
  artifacts:
    reports:
      dotenv: build.env
    paths:
      - build.env
    expire_in: 1 day
```

Key points:

- `build.env` is a file created by the script in the project working directory.
- `artifacts:reports:dotenv` tells GitLab to parse the file and supply the values to the pipeline.
- `artifacts:paths` is optional if you also want the file downloadable or inspectable as a regular artifact. Declaring `reports:dotenv` alone is sufficient for passing variables.
- `expire_in` defines artifact retention time. Choose an expiration appropriate for how long the pipeline needs it and your storage policy.
- `cat build.env` is appropriate only for non-sensitive metadata. Never use this to print secrets.

`printf` creates one line per variable. For data coming from external sources, validate and sanitize values before writing to ensure each value stays on a single valid line and cannot inject unexpected variables.

## 4. Receiving variables in downstream jobs

Jobs in later stages can receive the dotenv report from the producer job. When using `needs`, declare the producer and allow artifact downloads:

```yaml
deploy:
  stage: deploy
  image: docker:27-cli
  needs:
    - job: build_metadata
      artifacts: true
  script:
    - test -n "$APP_VERSION"
    - test -n "$IMAGE_TAG"
    - echo "Deploying version $APP_VERSION with image tag $IMAGE_TAG"
    - docker build -t "$CI_REGISTRY_IMAGE:$IMAGE_TAG" .
    - docker push "$CI_REGISTRY_IMAGE:$IMAGE_TAG"
```

GitLab provides `APP_VERSION` and `IMAGE_TAG` in the downstream job's environment. The job can use them like normal environment variables. If the dependency is declared with `artifacts: false`, artifacts from the producer are not downloaded and the dotenv report will not be passed through that dependency.

For jobs not using `needs`, GitLab downloads artifacts from previous stages by default. You can use `dependencies` to select specific earlier-stage jobs whose artifacts the consumer should download:

```yaml
deploy:
  stage: deploy
  dependencies:
    - build_metadata
  script:
    - echo "Deploying $APP_VERSION ($IMAGE_TAG)"
```

`needs` and `dependencies` serve different roles. `needs` defines DAG dependencies and can allow a job to start early once its dependencies complete. `dependencies` selects which artifacts to download in the standard stage model. Do not declare both `needs` and `dependencies` in the same job; when using `needs`, control dotenv downloading with `needs:artifacts`.

## 5. Complete example: generating metadata and deploying an image

The following pipeline generates metadata once, then uses the same tag for both building the image and deploying:

```yaml
stages:
  - prepare
  - package
  - deploy

generate_metadata:
  stage: prepare
  image: alpine:3.20
  script:
    - VERSION="${CI_COMMIT_TAG:-$CI_COMMIT_SHORT_SHA}"
    - printf 'RELEASE_VERSION=%s\nIMAGE_TAG=%s\n' "$VERSION" "$CI_COMMIT_SHORT_SHA" > release.env
  artifacts:
    reports:
      dotenv: release.env
    expire_in: 1 day

build_image:
  stage: package
  image: docker:27-cli
  services:
    - docker:27-dind
  needs:
    - job: generate_metadata
      artifacts: true
  script:
    - echo "$CI_REGISTRY_PASSWORD" | docker login "$CI_REGISTRY" -u "$CI_REGISTRY_USER" --password-stdin
    - docker build -t "$CI_REGISTRY_IMAGE:$IMAGE_TAG" .
    - docker push "$CI_REGISTRY_IMAGE:$IMAGE_TAG"

deploy_staging:
  stage: deploy
  image: alpine:3.20
  needs:
    - job: generate_metadata
      artifacts: true
    - job: build_image
      artifacts: false
  script:
    - echo "Deploy release $RELEASE_VERSION"
    - ./scripts/deploy.sh "$CI_REGISTRY_IMAGE:$IMAGE_TAG"
  environment:
    name: staging
```

In this example:

- `generate_metadata` creates `RELEASE_VERSION` and `IMAGE_TAG` after the pipeline has started.
- `build_image` receives the dotenv report to tag the container image.
- `deploy_staging` also receives the report to know the release version; it waits for `build_image` to finish without downloading artifacts from that job.
- `needs:artifacts: false` on `build_image` expresses that deployment only waits on the image build job, while the metadata variables come from `generate_metadata`.

This example assumes Docker-in-Docker is configured securely for the runner, the deployment script exists in the repository, and registry credentials are supplied via appropriate CI/CD variables. Do not write credentials into `release.env`.

## 6. Dotenv reports and dynamic environment variables

A real-world application often creates a review environment URL after deployment. The URL may depend on the hostname or address returned by the deployment platform. GitLab allows using a dotenv report to update `environment:url` after the deployment job finishes.

```yaml
deploy_review:
  stage: deploy
  script:
    - REVIEW_URL="$(./scripts/deploy-review.sh)"
    - printf 'DYNAMIC_ENVIRONMENT_URL=%s\n' "$REVIEW_URL" > deploy.env
  artifacts:
    reports:
      dotenv: deploy.env
  environment:
    name: review/$CI_COMMIT_REF_SLUG
    url: $DYNAMIC_ENVIRONMENT_URL
```

In this case, the deployment script creates the URL and writes it to the dotenv report. After the job finishes, GitLab reads the value to update the environment's URL. This is particularly useful because GitLab processes the URL after the job has generated the report.

Do not confuse updating `environment:url` after a job with using dotenv variables in `rules`. `rules` are evaluated when GitLab creates the pipeline, before the report exists. If you need job creation conditions based on generated data, design a multi-stage pipeline or use an appropriate orchestration mechanism instead of expecting dotenv to alter the running graph.

## 7. Dotenv file format and limitations

Dotenv reports use a simple format consisting of `KEY=VALUE` lines. This is neither a YAML file nor a shell script. Several important rules:

- The file must use UTF-8 encoding.
- Each variable sits on its own line.
- Variable names should only contain ASCII letters, digits, and underscores; names cannot start with a digit.
- Do not use shell syntax like `export KEY=value`.
- Do not include comment lines or blank lines.
- Values do not support multi-line data; do not use dotenv to pass certificates, keys, or large JSON payloads.
- Do not rely on variable interpolation syntax like `${OTHER_VAR}` inside the file; compute values before writing.
- Do not use dotenv to pass build files, directories, or large payloads; use regular artifacts.

Valid example:

```dotenv
APP_VERSION=2.4.1
IMAGE_TAG=8ac31f2
DEPLOY_REGION=ap-southeast-1
```

Invalid example:

```dotenv
export APP_VERSION=2.4.1
# version generated by build
MULTILINE_VALUE=first line
second line
```

GitLab enforces limits on dotenv report size and the number of inherited variables. Exact limits depend on your GitLab.com tier or GitLab Self-Managed configuration; Self-Managed administrators can adjust some limits. Therefore, keep reports small and pass only values genuinely needed by downstream jobs.

## 8. Availability timing and usage scope

A dotenv report is only valid after the producer completes and GitLab processes the artifact. This leads to several limitations:

| Usage Location | Can dotenv variables be used? | Explanation |
| --- | --- | --- |
| Producer's `script` | No, not as CI/CD variables produced by the report | The producer can use local shell variables or read the file it just created. |
| Downstream job's `script` | Yes | When the downstream job receives the report artifact from the producer. |
| `rules` | No | Rules are evaluated before the job producing the dotenv report runs. |
| `workflow:rules` | No | Pipeline creation is decided before runtime data exists. |
| `include:rules` | No | Include conditions are processed during pipeline creation. |
| `environment:url` | Yes, in cases supported by GitLab | GitLab can update the URL after the job publishes the dotenv report. |

Dotenv reports are typically used to pass data within the same pipeline. They do not become permanent project configuration variables and do not automatically carry over to independent pipelines or other pipelines. If you need to transfer data across pipelines, choose an artifact or API mechanism suited to that pipeline relationship.

## 9. Precedence rules and variable name collisions

Dotenv variables participate in GitLab's CI/CD variable resolution mechanism. If the same name is declared in multiple sources, the value a job receives depends on GitLab's variable precedence rules and applied variable scopes. Therefore, do not assume a value in dotenv always overrides all other variables.

To reduce errors:

- Use context-specific names such as `BUILD_IMAGE_TAG`, `RELEASE_VERSION`, or `REVIEW_APP_URL`.
- Avoid using predefined variable names like `CI_COMMIT_SHA`, `CI_JOB_ID`, or `CI_PROJECT_PATH`.
- Avoid colliding with project/group/instance variables or pipeline variables passed by users.
- Inspect actual values in downstream jobs without printing secrets.
- Document clearly which producer is responsible for creating a variable and which consumers use it.

If a downstream job receives an unexpected value, verify whether the report was downloaded, whether the variable name matches, and whether another source with higher precedence defines the same name.

## 10. Security when passing data with dotenv

A dotenv report is a pipeline artifact. Anyone with permission to access artifacts or corresponding jobs can view the report contents; the variables are also injected into downstream job environments. Therefore, pass only non-sensitive metadata.

Never put the following data into a dotenv report:

- Passwords, API tokens, access keys, or refresh tokens.
- Private SSH keys, private certificates, or kubeconfigs containing credentials.
- Secret contents from a vault or secret manager.
- Personal data or sensitive business data unnecessary for downstream jobs.

Secrets should be managed with protected CI/CD variables or an integrated secret manager. If a job needs a deployment token, provision a dedicated token scoped by project/environment with least privilege; dotenv should only pass non-sensitive version names, image tags, or URLs.

In addition, validate data before writing:

- Allow only valid characters in image tags, release versions, or environment slugs.
- Never concatenate content supplied by users or untrusted merge requests directly into a `KEY=VALUE` line without validation.
- Reject newline characters in values to prevent injecting extra unintended variables.
- Set appropriate artifact expiration and restrict artifact access permissions per project policy.
- Do not use `cat` to print reports if the data could contain sensitive information.

Example of validating an image tag before writing:

```bash
IMAGE_TAG="$CI_COMMIT_SHORT_SHA"
case "$IMAGE_TAG" in
  *[!a-zA-Z0-9_.-]*|'')
    echo 'Invalid IMAGE_TAG' >&2
    exit 1
    ;;
esac

printf 'IMAGE_TAG=%s\n' "$IMAGE_TAG" > build.env
```

## 11. Common errors and fixes

| Symptom | Possible Cause | How to Check and Fix |
| --- | --- | --- |
| Downstream job does not see variable | Producer did not create the file or did not declare `reports:dotenv`. | Check file path and producer log; ensure the file exists before the job ends. |
| Variable is empty in downstream job | Wrong key name, file not downloaded, or value not parsed as expected. | Check spelling, `KEY=VALUE` format, and `needs:artifacts`. |
| Job using `needs` does not receive dotenv | Dependency sets `artifacts: false` or does not list the producer. | Add producer to `needs` with `artifacts: true`. |
| Job using `dependencies` does not receive report | Producer is not listed in `dependencies` or is not in an earlier stage. | Check stage ordering and job list in `dependencies`. |
| GitLab rejects dotenv artifact | Invalid UTF-8, blank/comment lines, invalid syntax, or exceeds limits. | Recreate the file in simple format and reduce variable count/size. |
| Variable cannot be used in `rules` | Report is only available after producer runs. | Move condition to initial pipeline configuration or design an appropriate pipeline structure. |
| Environment URL does not update | Variable name in report differs from `environment:url` or job did not publish report. | Check key, report, and deployment log. |
| Variable value differs from expected | Name collides with a variable from a higher-precedence source. | Use a distinct context-specific name and check CI/CD variable scopes. |
| Downstream job runs but misses build files | Only dotenv variables were passed without file artifacts. | Declare `artifacts:paths` and download artifacts via `needs` or appropriate mechanism. |

When investigating, check in order: did the producer succeed; was the dotenv file created at the right path; did GitLab ingest the report; did the consumer download the artifact; does the variable name match; and is there another variable source with the same name.

## 12. Practice example: passing version and review URL

Suppose a team wants to create a review environment for each merge request. The deployment job generates the actual URL, and then a smoke test job uses that URL to call the endpoint.

```yaml
stages:
  - deploy
  - verify

deploy_review:
  stage: deploy
  script:
    - REVIEW_URL="$(./scripts/deploy-review.sh)"
    - case "$REVIEW_URL" in https://*) ;; *) echo 'Invalid Review URL' >&2; exit 1 ;; esac
    - printf 'REVIEW_APP_URL=%s\n' "$REVIEW_URL" > review.env
  artifacts:
    reports:
      dotenv: review.env
    expire_in: 1 day
  environment:
    name: review/$CI_COMMIT_REF_SLUG
    url: $REVIEW_APP_URL

smoke_test:
  stage: verify
  needs:
    - job: deploy_review
      artifacts: true
  script:
    - test -n "$REVIEW_APP_URL"
    - ./scripts/smoke-test.sh "$REVIEW_APP_URL"
```

In this example, `deploy_review` generates the URL and publishes it as a dotenv report. GitLab uses this value to update the environment URL. `smoke_test` receives the variable from the report via `needs` and runs tests against the newly deployed environment. If `artifacts: true` were omitted, the smoke test job would not receive the report via that dependency.

The exercise can be expanded by adding `RELEASE_VERSION`, `IMAGE_TAG`, or `DEPLOY_REGION` to the same report. Keep each report small, readable, free of secrets, and containing only values that consumers actually need.

## 13. Principles for using dotenv reports

- Use dotenv to pass small variables generated during job execution.
- Declare the file with `artifacts:reports:dotenv` and ensure the producer creates the file before exiting.
- Configure consumers to receive artifacts via `needs:artifacts` or `dependencies` as appropriate.
- Do not expect dotenv to be present in `rules`, `workflow:rules`, or inside the producer's own `script` as CI/CD variables.
- Follow the `KEY=VALUE` format and GitLab's size and variable-count limits.
- Use distinct, context-specific variable names to avoid conflicts with other variable sources.
- Never pass passwords, tokens, private keys, or secrets through dotenv reports.
- Use standard artifacts to transfer files and large payloads; dotenv only transfers metadata.
- Set artifact expiration and access permissions appropriate for the published data.
- Inspect producer, report, and consumer when a downstream variable is missing or has the wrong value.

Dotenv reports let jobs share metadata generated while a pipeline runs without storing long-lived variables in project configuration. When the producer formats the report properly and the consumer downloads the artifact appropriately, the pipeline can pass generated versions, image tags, or URLs in a clear, traceable, and controlled manner.
