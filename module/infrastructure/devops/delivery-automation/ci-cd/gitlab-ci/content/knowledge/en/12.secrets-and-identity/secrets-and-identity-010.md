# Preventing Secrets from Appearing in Logs, Artifacts, Caches, and Container Images

This lesson belongs to the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module. The module guides hands-on GitLab CI/CD pipeline design with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate software delivery securely.

Storing secrets in CI/CD variables or a secret manager only solves initial storage. During job execution, scripts can accidentally print values to logs, package secret files into artifacts, store credentials in caches, or bake them into a container image layer. Those copies can outlive the job, be downloaded by anyone permitted to read artifacts, be shared across pipelines, or be pushed to a registry.

The goal of this lesson is to keep secrets confined to the jobs that need them and prevent them from entering persisted or shared outputs. After this lesson, you will be able to identify leak paths across logs, traces, reports, artifacts, caches, and images; configure pipelines to save only required data; use BuildKit secret mounts when building images; and respond when a secret is found in an output.

## 1. Map of Leak Vectors

A secret may be delivered safely from a GitLab variable or secret manager yet still leak at the point of use. Track its entire lifecycle:

```mermaid
flowchart TD
    A[GitLab variable or secret manager] --> B[Job receives secret]
    B --> C{Script uses secret}
    C --> D[Logs and debug traces]
    C --> E[Artifacts and test reports]
    C --> F[Cache]
    C --> G[Docker build context and image layers]
    D --> H[Users permitted to view logs]
    E --> I[Users downloading artifacts/reports]
    F --> J[Other pipelines/jobs restoring cache]
    G --> K[Registry and users pulling images]
```

Each output has a different lifecycle and audience. Logs may be retained per job/project policy; artifacts can be downloaded; caches can be reused; images can persist in registries long-term. Therefore, enabling `masked` alone is never enough to protect all outputs.

| Channel | How a secret can enter | Primary risk |
| --- | --- | --- |
| Job logs | `echo`, shell tracing, failing commands, debug traces, environment dumps | Users with log read access see the secret or part of it |
| Artifacts/reports | Packaging `.env`, keys, configs, app logs, or reports containing headers/tokens | Secret is downloaded, shared, or retained after the job |
| Cache | Caching an entire home directory, config directory, or workspace containing credentials | Other jobs restore sensitive data; caches can be overwritten or poisoned |
| Container images | `COPY`ing secrets into build context, using `ARG`/`ENV`, writing secrets into layers | Secret remains in layers, image history, registry, or distributed images |

## 2. Keeping Secrets Out of Job Logs and Debug Traces

### Never print secret values

Do not use `echo`, `printf`, `cat`, `env`, `printenv`, or `set` to display secret values. Do not print full request headers, connection strings, environments, or client configurations if they may contain credentials.

Unsafe example:

```yaml
publish-package:
  script:
    - echo "$NPM_PUBLISH_TOKEN"
    - printenv
    - npm config set //registry.example.invalid/:_authToken "$NPM_PUBLISH_TOKEN"
    - npm publish
```

The first two commands can expose the token or other sensitive variables in job logs. `masked` may obscure some literal occurrences, yet it does not guarantee masking values that are encoded, split, transformed, or printed in contexts the masking engine does not recognize.

A safer version checks only for variable presence and runs the tool without printing values:

```yaml
publish-package:
  script:
    - test -n "${NPM_PUBLISH_TOKEN:-}" || { echo "Publish token is unavailable"; exit 1; }
    - npm config set //registry.example.invalid/:_authToken "$NPM_PUBLISH_TOKEN"
    - npm publish
    - rm -f .npmrc
```

This example does not print the token, though you must still check where `.npmrc` is created, its permissions, and cleanup. If the tool supports reading credentials from a file or stdin, prefer that method and place the file in a temporary directory with restricted permissions. Never upload auth config files into artifacts or caches.

### Avoid shell tracing and debug commands

Shell tracing such as `set -x` prints commands along with expanded values before executing them. If a command contains a token, password, or private path, the trace can write it to logs.

```bash
# Do not enable tracing in sections handling secrets
set +x
deploy-tool --token "$DEPLOY_TOKEN" --environment staging
```

If you must debug another part of a script, enable tracing only for sections that do not use secrets and turn it off before reading or passing secrets. Be careful with `CI_DEBUG_TRACE`: it is a verbose job debug mode that can expose variables and expanded commands. Never enable it on untrusted pipelines or jobs with production permissions just to inspect routine failures.

### Understanding Masked and Hidden properly

GitLab CI/CD variables can be marked `masked` to reduce the chance of literal values appearing in job logs. Some versions/variable forms also support `hidden` to prevent displaying the value again in the UI after saving. Neither attribute prevents processes inside the job from reading the secret.

Masked is not a general-purpose DLP filter. If a script prints part of a token, encodes it, concatenates it into another string, or sends it over the network, masking provides no protection. Thus, the primary rule remains: never print secrets, restrict debugging, and control which code is allowed to receive secrets.

### Restrict log read access

Grant job log viewing permissions only to roles that need them. Avoid sharing log links externally, never copy logs containing sensitive data into issues or chats, and apply log retention periods matching organizational policy. If logs must be retained for investigation, redact them before transferring to long-term storage.

## 3. Preventing Secrets from Entering Artifacts and Reports

Artifacts are meant to store job outputs such as binaries, release packages, test reports, or analysis files. GitLab retains artifacts after a job finishes and allows authorized users to download them. Therefore, treat every path in `artifacts:paths` as data leaving the job's temporary workspace.

Do not declare the entire repository or whole workspace as an artifact when only one output directory is needed. Avoid broad patterns like `paths: - .` or `paths: - '**/*'`, which can sweep up `.env` files, personal configs, keys, logs, and temporary directories.

Example storing only the build bundle:

```yaml
build-app:
  stage: build
  script:
    - npm ci
    - npm run build
  artifacts:
    name: "app-$CI_COMMIT_SHORT_SHA"
    paths:
      - dist/
    expire_in: 1 week
```

Here, only the `dist/` directory is saved. Before adopting this configuration, confirm `dist/` contains no `.env`, tokens, private keys, or config files generated from secrets. `expire_in` limits artifact lifetime, though it does not replace content verification and download permissions.

### Use `exclude` and explicit paths

`artifacts:exclude` can filter certain paths out of artifacts, yet the safest approach remains listing only the exact files to save. For example:

```yaml
package-app:
  script:
    - ./scripts/package.sh
  artifacts:
    paths:
      - build/release/
    exclude:
      - build/release/**/*.env
      - build/release/**/*.pem
      - build/release/**/credentials.json
```

`exclude` helps drop unwanted patterns within the artifact scope. Verify actual glob behavior and directory layouts; never rely on an exclude pattern to compensate for collecting the entire workspace. Avoid creating secrets inside the release directory in the first place whenever possible.

### Test reports can also contain secrets

JUnit reports, coverage reports, dotenv reports, application logs, and security reports can all contain internal URLs, request headers, connection strings, or environment variables. In particular, `artifacts:reports:dotenv` passes variables to subsequent jobs; putting a token into a dotenv report can save the secret as an artifact and expose it to downstream jobs.

```yaml
test-integration:
  script:
    - ./tests/integration.sh --report reports/junit.xml
  artifacts:
    when: always
    reports:
      junit: reports/junit.xml
    paths:
      - reports/summary.json
    expire_in: 3 days
```

Keep only required reports and configure applications to strip headers/tokens before writing reports. Never place `DEPLOY_TOKEN`, passwords, or private keys in dotenv reports. `when: always` can upload reports even when a job fails; inspect report contents on both passing and failing runs.

If an artifact contains a secret, delete the artifact per GitLab capabilities and retention policies, and simultaneously rotate/revoke the secret. Copies already downloaded or captured in backups may not be deleted along with the original artifact.

## 4. Preventing Secrets from Entering Caches

Caches speed up pipelines by reusing data such as downloaded dependencies. A cache is not a secret store, nor is it a guaranteed delivery channel for required outputs between jobs. If you accidentally cache a directory containing credentials, other jobs can restore sensitive data.

Directories to avoid caching if they may hold credentials:

- User home directories (`~`, `/root`, `/home/gitlab-runner`).
- `.npmrc`, `.pypirc`, `.netrc`, `.git-credentials`, and registry config files.
- `.docker/config.json`, cloud CLI directories such as `~/.aws`, `~/.azure`, `~/.config/gcloud`.
- `.ssh`, private keys, private certificates, `.env`, and runtime config files.
- The entire workspace or `.` when jobs might create temporary secret files.

Cache only reproducible dependency directories:

```yaml
variables:
  NPM_CONFIG_CACHE: "$CI_PROJECT_DIR/.npm-cache"

cache:
  key:
    files:
      - package-lock.json
  paths:
    - .npm-cache/
  policy: pull-push

install-and-test:
  script:
    - npm ci --cache "$NPM_CONFIG_CACHE"
    - npm test
```

This example caches the npm cache directory, not `.npmrc` or the home directory. Verify that the package manager does not write tokens into this cache directory. If it does, configure credentials in a separate temporary file outside the cache path and delete it after use.

### Cache keys and trust boundaries

Caches can be shared or restored across multiple jobs depending on keys and backend configuration. Never share the same cache key between trusted pipelines and pipelines from untrusted forks/branches if cache contents can be written or contain sensitive data. An untrusted pipeline could inject malicious content into a cache to affect other jobs if cache boundaries are not properly designed.

Separate caches by dependency type, lockfile, and trust level; use `policy: pull` for jobs that only need to read a cache; restrict untrusted jobs from writing to shared caches. Protected/non-protected cache separation and key suffixes depend on GitLab settings; verify your instance/project configuration rather than assuming all caches are automatically isolated.

Do not use caches to pass artifacts requiring precision between two jobs. Artifacts are tied to the producing job and managed by GitLab per pipeline; caches are performance optimizations that can expire, be overwritten, or be unavailable.

## 5. Preventing Secrets from Entering Container Images

Container images can consist of multiple layers. A secret copied into an image or written during a layer can persist in image history or earlier layers, even if a later layer deletes that file. Therefore, deleting a secret at the end of a Dockerfile does not guarantee the secret is gone from the image.

### Do not pass secrets via Dockerfile `ARG` or `ENV`

Do not use build arguments or environment variables to pass passwords/tokens into build commands if they can be recorded in metadata, history, build logs, or layers:

```dockerfile
# Unsafe: secret may persist in metadata or build output
ARG NPM_TOKEN
ENV NPM_TOKEN=$NPM_TOKEN
RUN npm config set //registry.example.invalid/:_authToken "$NPM_TOKEN" \
    && npm ci
```

`ARG` and `ENV` belong to non-sensitive settings such as runtime versions or build modes. Never treat `ARG` as a secret store. `ENV` also persists in the image's runtime configuration unless cleared in a later layer.

### Use BuildKit secret mounts

Docker BuildKit supports passing secrets into a build step via a temporary mount. A secret is not added to an image layer merely by being mounted; however, commands inside that build step could still intentionally copy or print its contents. Ensure the command uses the secret solely for authentication and does not persist it into outputs.

Dockerfile:

```dockerfile
# syntax=docker/dockerfile:1.7
FROM node:22-alpine AS dependencies
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc npm ci --omit=dev

FROM node:22-alpine AS runtime
WORKDIR /app
COPY --from=dependencies /app/node_modules ./node_modules
COPY src/ ./src/
USER node
CMD ["node", "src/index.js"]
```

In the pipeline, if `NPMRC_FILE` is a GitLab File variable:

```yaml
build-image:
  image: docker:27-cli
  services:
    - name: docker:27-dind
      alias: docker
  variables:
    DOCKER_HOST: tcp://docker:2375
    DOCKER_TLS_CERTDIR: ""
  script:
    - test -f "$NPMRC_FILE"
    - docker buildx build --secret id=npmrc,src="$NPMRC_FILE" -t "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" .
    - docker push "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA"
```

This example requires a Docker daemon/BuildKit and properly configured executor permissions; not every Docker executor needs or should use privileged Docker-in-Docker. In production environments, prefer organization-approved builders and secure registry authentication. Never enable `CI_DEBUG_TRACE` or log commands that might reveal sensitive paths/values during builds.

### Keep secrets out of the build context

The Docker build context is the set of files sent to the builder. If `.env`, private keys, or auth config files sit in the context, they can be sent to the builder even when the Dockerfile does not `COPY` them into the image. Use `.dockerignore` to exclude sensitive files:

```text
.env
.env.*
!.env.example
*.pem
*.key
id_rsa
id_ed25519
.ssh/
.aws/
.docker/config.json
.npmrc
.pypirc
.git/
```

This list is an example; adjust it to your project structure. `.dockerignore` lowers the risk of sending files into the build context, though it does not replace content verification. Do not place secrets in the build context directory unless necessary, and check whether the Dockerfile or build commands copy or generate sensitive data.

### Do not confuse multi-stage builds with stripping secrets from layer history

Multi-stage builds ensure only required outputs are copied from a build stage into the runtime stage. They do not automatically erase secrets written into layers of an earlier stage. If a secret was `COPY`ed or written to the filesystem in a build stage, that layer can still sit in images saved or cached by the builder. Use secret mounts to avoid writing secrets to layers in the first place; then copy only required binaries/dependencies to the runtime stage.

## 6. Auditing Images and Outputs Before Release

Before pushing images or uploading artifacts, inspect file lists and configurations to catch unintended data. You can run an organization-approved secret scanner or verification tool. Handle scan results carefully, because detection reports themselves can contain secret snippets or sensitive paths.

Image inspection checklist:

1. Review the Dockerfile and build scripts for `ARG`, `ENV`, `COPY`, or `RUN` references to secrets.
2. Verify `.dockerignore` and the build context directory.
3. Use BuildKit secret mounts for credentials required during build time.
4. Inspect image config, history, and filesystems across published stages.
5. Verify the image is pushed to the right registry/repository with appropriate pull permissions.
6. If a secret is found, rotate/revoke immediately; rebuild and release a new image after removing the cause.

Artifact/cache inspection checklist:

1. Review `artifacts:paths`, `artifacts:reports`, `artifacts:exclude`, and `cache:paths`.
2. Confirm only required files are stored; never upload the full workspace or home directory.
3. Check failure reports and logs when `when: always` is used.
4. Verify dotenv reports contain no tokens or passwords.
5. Separate caches by dependency and trust level; never cache credential directories.
6. Set appropriate artifact/cache expiration and access permissions.

## 7. Responding When a Secret Is Exposed

If a secret has appeared in logs, artifacts, caches, or images, treat it as compromised. Never merely delete a log line or rebuild an image and assume the incident is over.

Follow this sequence:

1. **Revoke or rotate the credential:** disable old tokens/keys or generate a new credential with least privilege. Prioritize blocking abuse immediately.
2. **Determine scope:** locate pipelines, jobs, artifacts, cache keys, image tags/digests, registries, and logging systems that may hold copies.
3. **Restrict access:** lock artifact/image/log download permissions if needed; pause jobs or runners that might continue spreading the secret.
4. **Delete copies per policy:** remove affected artifacts, caches, and images where supported by the system; handle backups or external copies per organizational process.
5. **Fix the root cause:** remove commands printing secrets, narrow artifact/cache paths, switch to file variables or secret mounts, and update `.dockerignore`.
6. **Verify:** run a new test pipeline, scan outputs, and confirm the old credential is no longer accepted.
7. **Document the incident:** record timestamps, scope, affected credentials, revocation actions, and preventive measures.

Deleting an artifact or image tag does not guarantee all copies are gone. Registries may retain layers or manifests per retention policy; caches may reside on shared backends; logs may have been forwarded to external systems. Revoking the credential is the most critical step to invalidate copied credentials.

## 8. Combined Configuration Example

The following example combines selective artifact retention, isolated dependency caching, and secret presence checks without printing values:

```yaml
stages:
  - test
  - package

variables:
  NPM_CONFIG_CACHE: "$CI_PROJECT_DIR/.npm-cache"

test-app:
  stage: test
  cache:
    key:
      files:
        - package-lock.json
    paths:
      - .npm-cache/
    policy: pull-push
  script:
    - test -n "${NPM_READ_TOKEN:-}" || { echo "NPM token is unavailable"; exit 1; }
    - npm ci --cache "$NPM_CONFIG_CACHE"
    - npm test
  artifacts:
    when: always
    reports:
      junit: reports/junit.xml
    paths:
      - reports/summary.json
    expire_in: 3 days

package-app:
  stage: package
  needs:
    - job: test-app
      artifacts: false
  script:
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 1 week
```

This example assumes the application produces sanitized JUnit and summary reports. If `NPM_READ_TOKEN` is used to authenticate against a registry, configure it in CI/CD settings or a secret manager; never write tokens into `package.json`, a committed `.npmrc`, or the cache directory. Ensure npm does not write credentials into `.npm-cache` and reports do not contain tokens.

In real pipelines, separate dependency authentication from build steps when you need to restrict which jobs receive secrets. Test jobs do not necessarily need deployment tokens; package jobs should not receive tokens if they only produce binaries. Each secret should be issued to the right job and the right ref/environment.

## 9. Pipeline Design Takeaways

- `masked` only reduces literal secret appearances in logs; it does not stop scripts from reading, transforming, or exfiltrating secrets.
- Never enable `CI_DEBUG_TRACE` or shell tracing around commands handling secrets; never dump the full environment.
- Declare only needed artifacts/reports; inspect reports on job failures too and avoid placing secrets in dotenv reports.
- Cache reproducible dependencies, never home directories, credential files, or entire workspaces.
- Separate caches by key and trust level; never let untrusted pipelines write to caches shared with release jobs.
- Never pass secrets via Docker `ARG`/`ENV`, copy secrets into build contexts, or write them into layers; use BuildKit secret mounts.
- Use `.dockerignore` to exclude sensitive files from build contexts and inspect images before pushing.
- When secret exposure is discovered, rotate/revoke first before cleaning up logs, artifacts, caches, images, and copies.

Protecting secrets means controlling every path data can take after a job receives it. When logs are kept clean, artifacts and caches hold only necessary outputs, and images are built with secret mounts and controlled build contexts, pipelines can automate testing and releases without turning intermediate outputs into credential stores.
