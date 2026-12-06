# Extending the Example to Run Tests and Produce a Packaged Artifact

## Objectives

After this lesson, you can extend a basic pipeline into three stages: testing source code, creating a build, and packaging the product. You will learn how to use `artifacts` to pass build outputs between jobs, verify conditions for the pipeline to proceed, and download the output package from GitLab.

This lesson belongs to the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module, focusing on hands-on GitLab CI/CD pipeline design with `.gitlab-ci.yml`. In this module, jobs, stages, rules, and runners combine to automate building, testing, packaging, and deployment; the example below completes the testing and packaging steps before you learn more complex release flows.

## Workflow

Suppose the repository contains a Node.js application with `package.json` and `package-lock.json`. In `package.json`, the project defines two scripts:

- `npm test` runs the automated test suite and returns a non-zero exit code if any test fails.
- `npm run build` creates the `dist/` directory containing the built files ready for packaging.

The pipeline will execute three stages in order:

1. **test:** install dependencies strictly according to the lockfile and run tests.
2. **build:** if tests succeed, build the application and save `dist/` as an artifact.
3. **package:** download the artifact from the build job, compress the `dist/` directory into `app.tar.gz`, and save the archive as a pipeline artifact.

```mermaid
flowchart LR
    A[Commit] --> B[test_app]
    B -->|Success| C[build_app]
    C -->|dist/ artifact| D[package_app]
    D --> E[app.tar.gz artifact]
    B -->|Failure| F[Pipeline failed]
```

GitLab runs stages in the declared order. Under the default configuration, jobs in a subsequent stage only start after required jobs in the previous stage finish successfully. Therefore, if `test_app` fails, `build_app` and `package_app` will not run in this standard pipeline.

## Prepare the Repository

The example needs a structure similar to the following:

```text
.
├── .gitlab-ci.yml
├── package.json
├── package-lock.json
├── src/
├── test/
└── scripts/
```

Actual directories and filenames depend on the application. What matters is that `npm test` runs the test suite and `npm run build` produces the `dist/` directory. If your project currently uses different commands or writes output to a different directory, adjust the commands and artifact paths to match.

`npm ci` requires a lockfile such as `package-lock.json`. This command installs dependencies according to the lockfile and suits CI environments that may be created fresh for each run. The example also uses the `node:22-alpine` image; the project's runner must support Docker images, such as a Docker executor or Kubernetes executor. If the runner uses a shell executor, use a runner environment with an appropriate Node.js version pre-installed and adjust the `image` configuration.

## Configure the Test, Build, and Package Pipeline

Place the following content in `.gitlab-ci.yml` at the repository root:

```yaml
stages:
  - test
  - build
  - package

default:
  image: node:22-alpine

test_app:
  stage: test
  script:
    - npm ci
    - npm test

build_app:
  stage: build
  script:
    - npm ci
    - npm run build
    - test -d dist
  artifacts:
    paths:
      - dist/
    expire_in: 1 week

package_app:
  stage: package
  dependencies:
    - build_app
  script:
    - tar -czf app.tar.gz dist/
    - ls -lh app.tar.gz
  artifacts:
    name: "app-$CI_COMMIT_SHORT_SHA"
    paths:
      - app.tar.gz
    expire_in: 1 week
```

The configuration uses `default:image` so jobs share the same Node.js environment. Each job may be executed by a runner in an isolated environment, so both `test_app` and `build_app` run `npm ci` to prepare dependencies independently. `package_app` only needs the `tar` utility and the downloaded build files.

### The `test_app` job verifies source code

`test_app` belongs to the `test` stage. The runner installs dependencies with `npm ci` and then runs `npm test`. The testing tool must return a non-zero exit code when it detects errors so GitLab marks the job as `failed`. If the test suite merely prints an error message while still exiting with code `0`, the pipeline could be marked as successful despite bugs in the application.

You can open the `test_app` job on GitLab to read the log, confirm the test command ran, and see which test failed. When the job fails, address the root cause before examining build and packaging results.

### The `build_app` job generates output and saves an artifact

`build_app` runs in the `build` stage, after the `test` stage. The job installs dependencies, runs `npm run build`, and then checks that the `dist/` directory was created. The `test -d dist` line helps the job fail fast if the build script did not create output at the expected location.

The `artifacts` section instructs GitLab to store the `dist/` directory after the job finishes. Paths in `artifacts:paths` are resolved relative to the repository's working directory. `expire_in: 1 week` sets the artifact retention period to one week under this configuration.

An artifact is a job output saved by GitLab for download or transfer to another job. Once a job finishes, the runner's working directory might no longer be reused for the next job; therefore, do not rely on jobs automatically seeing files in each other's workspaces.

### The `package_app` job consumes the artifact and creates a package

`package_app` runs in the `package` stage. Declaring `dependencies: - build_app` tells GitLab to download artifacts from the `build_app` job into this job's workspace. Thanks to this, the `tar` command can read `dist/` even if the package job executes on a different runner or workspace.

The `tar -czf app.tar.gz dist/` command creates a gzip-compressed archive named `app.tar.gz`. The subsequent `artifacts` section uploads that archive to GitLab. The displayed artifact name incorporates the short commit SHA via the `CI_COMMIT_SHORT_SHA` variable, helping distinguish packages built from different commits.

After the pipeline completes, you can open the `package_app` job and download `app.tar.gz` in the artifacts panel. This package is a build product ready to be passed to subsequent verification or deployment steps. Saving an artifact does not automatically deploy the application to a runtime environment.

## Artifacts and Cache Serve Two Different Purposes

`artifacts` stores outputs produced by the pipeline, such as `dist/`, test reports, or installer packages. They can be downloaded from GitLab or passed to jobs in subsequent stages. In this example, `build_app` creates the `dist/` artifact, and `package_app` receives it to produce `app.tar.gz`.

`cache` primarily reuses data to reduce runtime, such as a downloaded dependency directory. Cache might not exist on the next runner or could be invalidated; therefore, do not use cache as the mechanism for handing off mandatory build outputs between jobs. If you later add npm caching, still keep artifacts for `dist/` and release packages.

## Observe Results on GitLab

After saving `.gitlab-ci.yml`, committing, and pushing to GitLab, open **Build > Pipelines** and select the pipeline attached to that commit. You will see the three stages `test`, `build`, and `package` along with their corresponding jobs.

When everything succeeds, check in order:

1. Open `test_app`, confirm `npm ci` and `npm test` completed successfully.
2. Open `build_app`, confirm the build command created `dist/` and GitLab uploaded the artifact.
3. Open `package_app`, confirm `dist/` is present in the workspace, `tar` created `app.tar.gz`, and the artifact was saved.
4. Download `app.tar.gz` and inspect the package contents to verify the expected directory structure.

To inspect the archive on a machine with `tar` available, you can run:

```bash
tar -tzf app.tar.gz
```

The command above lists the archive contents without extracting them. If you need to inspect actual files, extract into a temporary directory and compare against the output in `dist/`.

## Troubleshooting Common Errors

| Symptom | Causes to check | How to fix |
| --- | --- | --- |
| `npm ci` fails | Missing `package-lock.json`, out-of-sync lockfile, or dependency cannot be installed. | Generate/update the lockfile using the project's workflow and commit it with the source code. |
| `npm test` fails | Tests detected a bug or the `test` script is not declared. | Read the log, fix the source code or script configuration; rerun tests before pushing. |
| `npm run build` does not create `dist/` | Build script does not exist, failed, or wrote output to another directory. | Check the log and fix the script or `artifacts:paths` to match the output. |
| `package_app` cannot find `dist/` | Artifact was not saved or the package job did not download the artifact from the build job. | Check `artifacts:paths` in `build_app` and the job name under `dependencies`. |
| Cannot create `app.tar.gz` | `dist/` is empty/missing or `tar` encountered an error. | Inspect the package job log and verify the contents of the input artifact. |
| Cannot download artifact later | The artifact expired per `expire_in` or was deleted per the project's storage policy. | Rerun the pipeline or adjust the retention duration based on project needs. |

If a job is in `pending` state, check whether a runner is active and meets the job's requirements. If the pipeline stops at the `test` stage, focus on the `test_app` log; if it stops at `build` or `package`, trace the artifacts and logs of the immediately preceding job.

## Practice Exercise

1. Add the three-stage configuration to `.gitlab-ci.yml` and validate the YAML with CI Lint.
2. Commit and push the configuration to a test branch.
3. Observe the pipeline running through `test_app`, `build_app`, and `package_app`.
4. Introduce a reproducible test failure, push the change, and confirm that the pipeline stops after the `test` stage.
5. Restore the test, run the pipeline to success, and download `app.tar.gz` from `package_app`.
6. List the contents of the archive to confirm the package contains the required output.

Once completed, you have a pipeline that enforces quality checks before producing a packaged deliverable. Subsequent lessons can expand this workflow with caching to speed up runs, test reports, branch or merge request rules, secrets management, and deploying artifacts to release environments.
