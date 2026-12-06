# Separating Build Secrets from Regular Job Environment Variables

> **Chapter:** Integrating Images into Continuous Integration and Delivery

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle. When an image build pipeline needs to access private package registries, internal repositories, or artifact signing services, it may require tokens, passwords, or SSH keys. This information constitutes **build secrets**: sensitive data provided exclusively to the exact build step that needs it.

Regular CI job environment variables have a much broader scope. A variable declared at the job level can appear across multiple steps, be inherited by child processes, get printed during debugging, or accidentally become a build argument. If secrets are placed into a Dockerfile via `ARG`, `ENV`, or `COPY`, their values can be persisted in metadata, image layers, logs, or artifacts. CI secret management must be separated from how the Docker builder receives secrets: CI retrieves the secret from a secure store and grants it to the build step briefly; BuildKit mounts the secret into the specific `RUN` instruction; and the build command uses the secret without writing it into the resulting filesystem or outputs.

This lesson explains how to design that flow with BuildKit, Docker Buildx, and Docker Compose, how to use file secrets, environment-backed secrets, and SSH agents, as well as verification steps to ensure secrets do not leak into images, caches, logs, or artifacts.

## 1. Distinguishing Build Secrets, Environment Variables, and Runtime Secrets

Different categories of data can appear in the same pipeline while serving distinct purposes and lifecycles:

| Data Type | When Used | Intended Scope |
|---|---|---|
| Job configuration variable | Selecting image tag, service name, build mode, artifact path | The job or step needing it |
| Build secret | Authenticating to package registries, fetching private dependencies, accessing private source during build | A single instruction or build phase |
| Runtime secret | Authenticating the application with databases, APIs, or services when the container runs | The running container/service needing it |
| Build argument | Non-sensitive parameters influencing how the build runs | Instructions requiring the parameter |
| Image configuration | Non-secret defaults such as `WORKDIR`, `USER`, `ENTRYPOINT` | The image and containers created from it |

Examples:

- **`IMAGE_TAG=commit-abc123`** is a regular job configuration variable.
- A token for reading private packages is a build secret.
- The application's database password is a runtime secret.
- **`NODE_ENV=production`** may be a build or runtime configuration depending on how the app uses it, but it is not a secret.

Do not pass a runtime database password into the build simply because the variable already exists in the pipeline. The image should contain the program and runtime dependencies; runtime authentication credentials are provided at deployment time via the platform's secret store.

## 2. Why Not Pass Secrets via `ARG` or `ENV`?

An easy-to-write but dangerous approach:

```dockerfile
FROM node:22-alpine
ARG NPM_TOKEN
ENV NPM_TOKEN=$NPM_TOKEN
RUN npm ci
```

Build:

```bash
docker build --build-arg NPM_TOKEN="$NPM_TOKEN" .
```

This approach is unsuitable for sensitive data. Build arguments and environment settings in a Dockerfile can appear in image metadata, build history, provenance, or build observability systems depending on the builder and configuration. `ENV` also persists the value in the image configuration and is inherited when containers run. Unsetting a variable in a later instruction does not guarantee removing traces from earlier layers or metadata.

The following practices must also be avoided:

- Running `echo` to print tokens into logs.
- Writing a token to a file in the image and deleting the file in a subsequent layer.
- `COPY`-ing a `.env` file containing credentials into the image.
- Passing secrets via `--build-arg`, even if you intend to clear the `ARG` immediately afterward.
- Embedding secrets in URLs with `user/password` because URLs can appear in logs.
- Using `set -x`, shell tracing, or debug commands that print the full environment.
- Packaging credential files into intermediate artifacts and passing them to other jobs without controls.

A file created in one layer and deleted in the next can still exist in the earlier layer. Therefore, deleting a secret after copying it is not a reliable mitigation.

## 3. How BuildKit Secret Mounts Work

BuildKit provides secret mounts for individual `RUN` instructions. The secret is passed from the client or CI runner to the builder and mounted temporarily into that instruction's process. Secrets are not automatically committed into filesystem layers like ordinary files.

Flow diagram:

```mermaid
flowchart TD
    A["CI secret store"] --> B["Build job retrieves secret under control"]
    B --> C["docker buildx --secret"]
    C --> D["BuildKit secret provider"]
    D --> E["RUN --mount=type=secret"]
    E --> F["Package manager authenticates and downloads dependencies"]
    F --> G["Image layer contains only build output"]
    G --> H["Scan, sign, and push image"]
```

Three elements must match:

1. **Client-side secret source:** a file or environment variable provided by CI.
2. **Secret ID:** the identifier used in the build command and Dockerfile, e.g., **`npmrc`**.
3. **Mount in Dockerfile:** the `RUN` instruction declaring the secret ID and mount target.

Dockerfile example:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS build
WORKDIR /app

COPY package.json package-lock.json ./

RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci

COPY src/ ./src/
RUN npm run build
```

In this example:

- **`id=npmrc`** must match the ID passed to `docker buildx build`.
- **`target=/root/.npmrc`** mounts the secret contents to the npm configuration file path.
- **`required=true`** causes the build to fail if the secret is not provided.
- The file is only present during that `RUN` instruction; other instructions cannot automatically see this mount.
- `npm ci` uses the configuration to authenticate, while the secret file is not included in the final image simply from being mounted.

BuildKit secret mounts are mounted read-only by default. However, commands executed inside `RUN` can still actively read, print, copy, or write out the secret contents. Mounting reduces accidental persistence; it does not replace writing safe build commands.

## 4. Passing Secrets from a File

A file source is often the easiest option to control because CI can supply a temporary secret file or materialize a secret from a vault.

Example where `NPMRC_FILE` holds only the path to the credential file:

```bash
docker buildx build \
  --secret id=npmrc,src="$NPMRC_FILE" \
  --tag registry.example.com/orders/api:ci \
  .
```

Dockerfile side:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine
WORKDIR /app

COPY package.json package-lock.json ./

RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci
```

The secret `.npmrc` file may contain a registry access token. That file should be created or supplied by CI's secret manager with restricted read permissions and a short lifetime. Never commit files containing tokens to the repository.

A non-secret `.npmrc` can still be committed if it only specifies registries and public configuration. When needed, mount a separate authentication file directly to the path read by the package manager. Ensure real credential files never enter the build context.

### 4.1. Controlling Secret Files in CI

If CI supplies a secret file:

- Place the file in a runner-managed temporary directory.
- Pass the file path only to the build step that needs it.
- Restrict read permissions on the file as supported by the runner.
- Do not print the file contents to logs.
- Delete the temporary file after the build if CI does not clean it up automatically.
- Do not upload secret files as artifacts or caches.
- Do not share secret files across unrelated jobs.

If CI only provides the secret as a string, materialize it to a temporary file with restricted permissions or use BuildKit's direct environment source. Avoid placing literal secret values on the command line since commands can be recorded in shell history or process diagnostics.

## 5. Passing Secrets from an Environment Variable

Buildx supports sourcing secrets from an environment variable in the calling process:

```bash
docker buildx build \
  --secret id=npmrc,env=NPMRC_CONTENT \
  --tag registry.example.com/orders/api:ci \
  .
```

In this example, `NPMRC_CONTENT` is the environment variable holding the authentication config file content; `id=npmrc` is the ID used by the Dockerfile. On the Dockerfile side, it still mounts as a file:

```dockerfile
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci
```

This avoids turning the secret into a build argument or an image `ENV`. However, the source variable still exists in the environment of the CI process granted the secret. Therefore, scope the variable strictly to the build step rather than exporting it across the whole job or pipeline unnecessarily.

With Dockerfile frontends supporting secret mounts into environment variables, you can use:

```dockerfile
# syntax=docker/dockerfile:1.10
RUN --mount=type=secret,id=npm_token,env=NPM_TOKEN,required=true \
    npm ci
```

In this form, BuildKit injects the secret into the environment of that specific `RUN` command. Use a frontend syntax compatible with your builder version; if broad compatibility is needed, mounting as a file is usually clearer and more widely supported.

Do not confuse `--secret id=...,env=...` with `--build-arg`. Both can read data from the CI environment, but only secrets declared via `--secret` pass through BuildKit's secret provider and mount mechanism.

## 6. Complete Example: Installing Dependencies from a Private npm Registry

Suppose an application uses private packages and needs `.npmrc` to authenticate. Repository structure:

```text
orders-api/
├── Dockerfile
├── .dockerignore
├── package.json
├── package-lock.json
└── src/
    └── index.js
```

Dockerfile:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS build
WORKDIR /app

COPY package.json package-lock.json ./

RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci

COPY src/ ./src/
RUN npm run build

FROM node:22-alpine AS runtime
WORKDIR /app
ENV NODE_ENV=production
COPY --from=build /app/dist/ ./dist/
CMD ["node", "dist/index.js"]
```

`.dockerignore`:

```gitignore
.git
node_modules
.env
.env.*
.npmrc
coverage
*.log
```

Here, `.npmrc` containing credentials does not belong in the repository and is excluded from the build context. CI supplies a separate credential file and runs:

```bash
docker buildx build \
  --secret id=npmrc,src="$NPMRC_FILE" \
  --tag registry.example.com/orders/api:1.2.0 \
  --push \
  .
```

The build stage uses the secret to download dependencies. The runtime stage receives only the artifacts needed to execute. No instruction copies credential files into the image.

This example assumes the build command produces a `dist/` directory and the app can run solely from that artifact. If the application requires production dependencies at runtime, design an additional step to install production dependencies or copy only the needed dependency tree; never copy credentials just to resolve runtime dependencies.

## 7. Limiting Secret Scope Within a CI Job

The CI secret manager stores and controls access. BuildKit delivers the secret into the specific build instruction. Both layers must be configured together.

A job should:

1. Retrieve secrets from the secret store based on repository, environment, or workload permissions.
2. Expose the secret only to the build step needing authentication.
3. Invoke Buildx with `--secret`.
4. Avoid passing secrets to test, lint, or publish steps if they do not need them.
5. Never print environments or secret files during error handling.
6. Revoke or expire credentials per policy after use.

General pipeline example where `CI_SECRET_FILE_NPMRC` is a file path supplied by the CI secret store:

```yaml
steps:
  - name: Build and publish image
    env:
      NPMRC_FILE: $CI_SECRET_FILE_NPMRC
      IMAGE_TAG: $CI_COMMIT_SHA
    run: |
      docker buildx build \
        --secret id=npmrc,src="$NPMRC_FILE" \
        --tag "registry.example.com/orders/api:$IMAGE_TAG" \
        --push \
        .
```

Variable names and secret interpolation syntax depend on the CI provider. This example illustrates passing a runner-materialized secret file; map `CI_SECRET_FILE_NPMRC` to the appropriate secret file mechanism in your actual CI system.

If CI only provides the secret as an environment variable:

```yaml
steps:
  - name: Build image
    env:
      NPMRC_CONTENT: $CI_SECRET_NPMRC_CONTENT
    run: |
      docker buildx build \
        --secret id=npmrc,env=NPMRC_CONTENT \
        --tag "$IMAGE_TAG" \
        .
```

Secret variables should be provided only inside the build step. Do not declare them at the workflow/job level if other steps do not need access. If the provider only supports job-level declarations, split sensitive builds into a separate job with restricted permissions.

### 7.1. Avoiding Secrets in Logs

Many CI providers mask registered secrets in logs, but masking is not a standalone security boundary. Secrets can be transformed, encoded, sliced, or printed through tools in ways that bypass masking.

Never run:

```bash
env
printenv
set -x
echo "$NPMRC_CONTENT"
cat "$NPMRC_FILE"
```

Never enable debug tracing in steps handling secrets unless you have verified how sensitive data is stripped. On authentication errors, print only error codes, package names, and non-sensitive context; never print request headers or credential contents.

### 7.2. Restricting Credential Permissions

Tokens used during builds should follow least privilege:

- Read-only access to the required packages or repositories.
- Scoped to specific namespaces/projects.
- Short-lived and revocable.
- Avoid personal tokens with administrative permissions when a deploy/read-only token suffices.
- Separate credentials across development, staging, and production when required by policy.
- Never grant secrets to builds from untrusted pull requests.

Specifically, pipelines building from forks or external pull requests may run code modified by the submitter. If a build step receives secrets, malicious code in the Dockerfile or package scripts could read the secret mount and exfiltrate it. Never grant secrets to untrusted builds. Use separate approval-gated jobs or skip private resource access for untrusted sources.

## 8. Using SSH Mounts for Private Dependencies or Sources

If a build must clone a private Git repository over SSH, do not copy private keys into the image. BuildKit supports SSH mounts to forward an SSH agent or socket to a single instruction.

Dockerfile:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20 AS source
RUN apk add --no-cache git openssh-client
RUN mkdir -p -m 0700 /root/.ssh
RUN --mount=type=ssh,id=default \
    git clone git@github.com:example/private-library.git /src/private-library
```

Build:

```bash
docker buildx build \
  --ssh default="$SSH_AUTH_SOCK" \
  --tag app:dev \
  .
```

SSH agent forwarding lets the process authenticate through the agent without copying private keys into layers. Configure `known_hosts` and verify host keys per security policy; do not disable host key checking just to make builds pass faster.

SSH mounts and secret mounts serve distinct purposes:

- Secret mounts suit tokens, authentication config files, or data-based credentials.
- SSH mounts suit SSH agents/sockets when tools require the SSH protocol.
- Both must be scoped strictly to the instruction that actually needs access.

## 9. Build Secrets in Docker Compose

Compose supports declaring secrets at the project level and granting them to a service build. Example using an environment variable source:

```yaml
services:
  api:
    build:
      context: .
      secrets:
        - npmrc

secrets:
  npmrc:
    environment: NPMRC_CONTENT
```

Dockerfile:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine
WORKDIR /app

COPY package.json package-lock.json ./
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci
```

Compose forwards the secret into the build under ID `npmrc`. The secret source must still be securely supplied in the Compose command's environment; avoid embedding token contents directly in committed Compose files.

File sources can also be used if CI provides credentials as files and your Compose version supports the corresponding source configuration. Check the documentation for your Compose version to verify syntax and limitations. Build secrets here serve only the build; if the runtime container needs secrets, declare runtime secrets separately rather than assuming build secrets persist after deployment.

## 10. Secrets Are Not Automatically Safe Just by Using Mounts

BuildKit does not commit mounted secrets into layers in the usual way, yet the commands executed can still leak the secret.

Risky examples:

```dockerfile
RUN --mount=type=secret,id=token \
    cat /run/secrets/token
```

```dockerfile
RUN --mount=type=secret,id=token \
    cp /run/secrets/token /app/token.txt
```

```dockerfile
RUN --mount=type=secret,id=token \
    curl -H "Authorization: Bearer $(cat /run/secrets/token)" \
      https://example.invalid/debug
```

The first example prints the secret to build logs. The second writes the secret into a layer. The third can expose the secret in command diagnostics, proxy logs, or unintended endpoints. Never perform these operations in real builds.

A safe command using secrets should:

- Read the secret from its exact mount location.
- Use it solely to authenticate to the intended endpoint.
- Never print sensitive values or headers.
- Never copy secret files into output directories.
- Never embed secrets into generated configs, source maps, or debug bundles.
- Produce only artifacts needed for runtime.
- Fail clearly if the secret is missing or invalid.

If a package manager writes a config file containing a token into the home directory, check the tool's behavior and ensure that file is never copied to a later stage. Preferably, use the secret mount directly as the config file so the tool reads it without writing credentials to a filesystem layer.

## 11. Build Cache and Secret Lifecycles

BuildKit does not normally incorporate secret mount contents into cache keys. This prevents token changes from leaking values through cache metadata, but it also means changing a secret does not necessarily re-run the instruction if other inputs remain unchanged.

Example: an `npm ci` layer is cached. The registry token expires and is rotated. If the build step hits cache completely, the package manager might not run again, meaning the pipeline has not actually validated the new token.

Distinguish between cases:

- If the secret is used solely for authentication and the artifact is fully determined by the lockfile, reusing valid cache is acceptable.
- If you need to verify a new credential or new access permissions, force the necessary step to re-run in a controlled test.
- If build output depends on content authorized by the secret, use a non-sensitive cache-busting identifier or redesign inputs so the cache reflects required changes.
- Never use the secret value itself as a cache key or build argument.

Example using a non-sensitive cache version variable:

```dockerfile
ARG PRIVATE_DEPENDENCY_REVISION=1
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci
```

When you need to refresh results, change `PRIVATE_DEPENDENCY_REVISION` to a non-secret version or revision identifier to invalidate that step. Never put tokens in this `ARG`.

You can verify whether the build actually re-runs using plain progress output:

```bash
docker buildx build --progress=plain \
  --secret id=npmrc,src="$NPMRC_FILE" \
  --tag app:debug \
  .
```

Do not wipe the entire cache just to verify a token if you can re-run the specific stage or instruction being tested. Caches may be shared across multiple builds, and broad pruning can slow down other pipelines.

## 12. Secrets in Multi-Stage Builds

Multi-stage builds separate the build environment from the runtime image. However, merely using multiple stages does not automatically guarantee secret safety. Inspect every instruction that copies artifacts between stages.

Example:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS build
WORKDIR /app

COPY package.json package-lock.json ./
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci

COPY src/ ./src/
RUN npm run build

FROM node:22-alpine AS runtime
WORKDIR /app
ENV NODE_ENV=production
COPY --from=build /app/dist/ ./dist/
CMD ["node", "dist/index.js"]
```

The runtime stage receives only `dist/`. Avoid `COPY --from=build /root/ /root/` or copying the entire build home directory if it could contain config files holding credentials. Inspect the output contents and layers of each stage.

If runtime dependencies are required, copy only the exact directories or install production dependencies via an appropriate step. Never transfer secret files from the build stage to the runtime stage.

## 13. Distinguishing Build Secrets from Runtime Secrets

A package token may only be required during build. Conversely, an application may need an API key at runtime. Do not reuse a single variable across both phases.

Build secret example:

```bash
docker buildx build \
  --secret id=npmrc,src="$NPMRC_FILE" \
  --tag registry.example.com/orders/api:1.2.0 \
  --push \
  .
```

Runtime secret example in Compose:

```yaml
services:
  api:
    image: registry.example.com/orders/api:1.2.0
    secrets:
      - database_password

secrets:
  database_password:
    file: ./secrets/database_password.txt
```

With runtime secrets, the application reads the secret file mounted into the container by the Compose/runtime mechanism. Source files must be managed outside the repository with appropriate access permissions. Never put a database password into a Dockerfile or build secret if the application only needs it at runtime.

If a credential is genuinely needed at both build and runtime, evaluate whether two separate credentials with distinct permissions and lifetimes can be used. For example, a read-only package registry token during build, and a database credential scoped strictly to the production environment's database at runtime.

## 14. Managing Secret Rotation and Revocation

Secrets can leak, expire, or require periodic rotation. A rotation workflow should include:

1. Create a new credential with least-privilege permissions.
2. Update the CI secret store.
3. Run a test build to verify the builder receives the new secret.
4. Deploy artifacts via the release workflow.
5. Confirm pipelines and workloads no longer use the old credential.
6. Revoke the old credential.
7. Audit logs, caches, artifacts, and repositories for any signs of exposure.
8. Record the timestamp, scope, and person responsible for the rotation.

Never commit a new token to source control to replace an old token. If a secret is found committed, removing it from the current file is not enough; immediately revoke the credential and handle repository/artifact history per incident response procedures.

Build secret mounts reduce the chance of secrets being stored in images, but they cannot recall a token already exfiltrated by a malicious build command or dependency. Use narrowly scoped, short-lived tokens and grant them only to trusted builds.

## 15. Inspecting Images and Logs After Building

After building, inspect all layers where data could persist:

- Image configuration and environment.
- Image history.
- Filesystem contents of the final stage.
- Build logs and CI step outputs.
- Build cache and exported caches.
- SBOMs, provenance, and auxiliary artifacts.
- Temporary files in the runner workspace.
- Registry metadata and build records.

Some inspection commands:

```bash
docker image inspect registry.example.com/orders/api:1.2.0
docker history --no-trunc registry.example.com/orders/api:1.2.0
```

You can run a one-off container to check for unexpected paths in the final image:

```bash
docker run --rm --entrypoint sh \
  registry.example.com/orders/api:1.2.0 \
  -c 'find / -maxdepth 4 -name ".npmrc" -o -name "token.txt" 2>/dev/null'
```

The command above merely illustrates checking for specific filenames; expand it to cover locations and types of secrets that could be written. Never print contents of suspected files to logs. Use dedicated secret scanners or verification tools on images and repositories.

Checking `docker history` alone is insufficient to prove no secrets exist: secrets can hide in layer files, other metadata, artifacts, or logs. Scan the filesystem/layers and audit pipeline outputs.

## 16. Troubleshooting Build Secrets

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Build reports secret not found | Wrong ID or missing `--secret` flag | Compare ID in CLI and Dockerfile |
| Mounted file does not exist | Wrong target, missing file source, or optional secret | Check path and set `required=true` |
| Package manager returns 401/403 | Expired token, wrong scope, or wrong registry URL | Check token permissions without printing the token |
| Build passes locally but fails in CI | CI did not supply secret or runner uses wrong builder | Check secret mapping and BuildKit availability |
| New secret supplied but build did not re-run | Instruction served from cache | Check cache hits and re-run step under control |
| Token appears inside image | Used `ARG`/`ENV`/`COPY` or command wrote a file | Inspect Dockerfile, layers, and final stage |
| Token appears in logs | Shell tracing, `echo`, or package manager debug mode | Disable tracing and limit output |
| Build from pull request lacks secret | CI policy blocks secrets on untrusted sources | Design separate job or skip private resource access |

When investigating authentication failures, never ask developers to paste tokens into chats, tickets, or logs. Simply verify that the token exists, is unexpired, and has the right scope using safe verification mechanisms in the secret manager or registry.

## 17. Checklist for Secure Build Secret Design

### Secret Store and CI Jobs

- [ ] Secrets are stored in a CI secret manager or approved vault.
- [ ] Credentials have minimal scope and appropriate lifetimes.
- [ ] Only required build steps receive the secret.
- [ ] Builds from forks or untrusted sources do not receive secrets.
- [ ] Shell tracing or full environment printing is disabled in sensitive steps.
- [ ] Temporary secret files have restricted permissions and are cleaned up after use.

### Dockerfile and BuildKit

- [ ] Builder supports BuildKit and the Dockerfile syntax in use.
- [ ] Secrets are passed via `--secret`, never `--build-arg`.
- [ ] Secret ID in CLI matches `RUN --mount=type=secret`.
- [ ] Mount appears only on instructions requiring authentication.
- [ ] `required=true` is used when a missing secret must fail the build.
- [ ] Build commands do not print or copy secrets into filesystem outputs.
- [ ] Multi-stage builds copy only necessary artifacts to the runtime stage.
- [ ] SSH private keys are forwarded via SSH mounts when appropriate, never copied into the image.

### Artifacts and Operations

- [ ] `.dockerignore` excludes credential files and local secrets from the context.
- [ ] Image config, history, and filesystem have been inspected.
- [ ] Logs, caches, and intermediate artifacts contain no secrets.
- [ ] Build reports/SBOMs/provenance contain no credentials.
- [ ] Build cache is controlled and rotation is accounted for.
- [ ] Runtime secrets are supplied separately at deployment time.
- [ ] Credential rotation and revocation procedures are established.
- [ ] Evidence confirms the build uses the proper secret mechanism without persisting values in the image.

## 18. Conclusion

Separating build secrets from regular job environment variables means restricting when, where, and for how long credentials are available. CI should retrieve secrets from a secret store, supply them strictly to the build step, and pass them to BuildKit via `--secret` or SSH mounts. The Dockerfile declares `RUN --mount=type=secret` so package managers or build tools read credentials only in the required instruction. Secret values should never pass through `ARG`, `ENV`, `COPY`, command outputs, or artifacts.

After building, inspect the image configuration, history, filesystem, logs, caches, and artifacts; and verify runtime secrets are provided separately when containers are deployed. Use least-privilege, short-lived credentials, restrict builds from untrusted sources, and maintain a rotation process. Mount mechanisms reduce accidental secret persistence, while ultimate security relies on CI permissions, build code integrity, and how commands handle credentials.
