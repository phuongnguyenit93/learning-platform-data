# Runtime Configuration and Sensitive Information Management

## Why ARG, ENV, Layers, and Build Logs Are Unsuitable for Storing Secrets

Secrets are data that must be protected from unauthorized users or processes—such as database passwords, access tokens, private keys, credentials for downloading private dependencies, signing keys, and certificates with private keys. A Docker image can be stored in registries, build caches, developer machines, CI runners, and multiple deployment environments. If secrets are introduced into a Dockerfile via `ARG`, `ENV`, `COPY`, written into a layer, or printed to build logs, that data can persist alongside the artifact and storage systems longer than intended.

`ARG` serves to pass parameters during the build phase; `ENV` stores environment variables in the image configuration and can pass them to processes at runtime. Image layers are stored and distributed content units; deleting a file in a later layer does not erase bytes already written in an earlier layer. Build logs may be stored in CI, observability systems, and build histories. None of these mechanisms provides secret lifecycles, fine-grained access control, rotation, or revocation like a secret manager.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, and managing networking, storage, resources, security, and the deployment lifecycle. Proper secret management protects both the build pipeline and running containers: artifacts contain only the application and non-sensitive configuration, while secrets are supplied strictly to the step or workload that needs them.

### 1. Distinguishing Regular Configuration and Secrets

Not all configuration is a secret. Service names, ports, log levels, application modes, or public URLs can be managed as regular configuration. Passwords, tokens, private keys, and data capable of granting access must be protected as secrets.

| Data Type | Examples | Appropriate Management |
|---|---|---|
| Non-sensitive configuration | `APP_PORT=8080`, `LOG_LEVEL=info` | Dockerfile `ENV` defaults or runtime configuration |
| Build parameters | `BUILD_MODE=release`, toolchain version | `ARG` or controlled build parameters |
| Private package access credentials | npm token, Maven repository password | BuildKit secret mount or SSH mount |
| Runtime application credentials | Database password, API token | Secret manager/orchestrator secret, file mount, or workload identity |
| Artifact signing keys | Private signing key | KMS/HSM or signing service with short-lived permissions |
| Public certificates | CA certificate or public certificate | Can be packaged if policy permits |
| Certificate private keys | TLS private key | Secret store, mounted with restricted file permissions |

A value does not become secure simply because a variable name starts with `SECRET_` or a file sits inside a `secrets` folder. Evaluate where data is stored, who can read it, which logs are retained, which caches are shared, and how credentials are revoked if exposed.

### 2. Why `ARG` Is Not a Channel for Passing Secrets

`ARG` is used to pass values into the build process:

```dockerfile
FROM alpine:3.20
ARG BUILD_MODE=release
RUN echo "Building in ${BUILD_MODE} mode"
```

Build arguments are passed with `--build-arg`:

```bash
docker build \
  --build-arg BUILD_MODE=release \
  -t example/app:1.0 .
```

`ARG` is useful for compiler versions, build profile selection, or non-secret parameters. It is not a secret store because values can be recorded in build metadata, image history, provenance, or logs depending on the builder, provenance mode, and how the Dockerfile uses the variable.

Unsafe example:

```dockerfile
FROM alpine:3.20
ARG PRIVATE_TOKEN
RUN curl -H "Authorization: Bearer ${PRIVATE_TOKEN}" \
    https://packages.example.com/private-artifact
```

Build:

```bash
docker build \
  --build-arg PRIVATE_TOKEN=very-sensitive-value \
  -t example/app:1.0 .
```

The value can appear in shell command history, process invocations, build metadata, or logs. Depending on the builder and command execution, the command with substituted variables may be saved in history or printed. Even if `ARG` does not become a runtime environment variable in the final image, that does not mean the value was protected throughout the build process.

Some build tools generate provenance containing information about build arguments. Provenance modes and detail levels vary; do not rely on the assumption that a specific builder will always strip every build argument from metadata. Treat build arguments as potentially exposed data and never pass credentials through them.

### 3. Why `ENV` Is Unsuitable for Storing Secrets

The `ENV` instruction stores values in the image configuration:

```dockerfile
FROM alpine:3.20
ENV APP_ENV=production
ENV DATABASE_PASSWORD=super-secret-password
```

`APP_ENV` is non-sensitive configuration that may make sense as a default. `DATABASE_PASSWORD` is a secret and should not be written in the Dockerfile. `ENV` values can be viewed in the image configuration and are supplied to the process when the container runs.

Image metadata can be inspected:

```bash
docker image inspect \
  --format '{{json .Config.Env}}' \
  example/app:1.0
```

Anyone with permission to read the image or access the Docker daemon can view this configuration. When a container is created, environment variables can also appear in container configuration, inspection tools, process environments, or diagnostic data depending on system permissions.

Even when secrets are not baked into the image and are instead passed at runtime:

```bash
docker run -e DATABASE_PASSWORD=super-secret-password example/app:1.0
```

the secret is still placed into the container's environment. Processes with sufficient privileges on the host/container can read process environments through OS interfaces; debugging tools, crash dumps, telemetry, or application logs can also accidentally record the value. Some platforms and workloads still use environment variables to supply secrets for compatibility, but you should understand the access scope and prefer secret file/secret manager mechanisms when appropriate.

### 4. Why Deleting a Secret in a Later Layer Does Not Erase Earlier Data

Docker images are typically built from multiple filesystem layers. One instruction can create a layer containing a file; a subsequent instruction creates another layer representing changes. When a file is created in an earlier layer and deleted in a later layer, the old layer still contains the original data. The later layer only records the deletion operation (such as a whiteout in overlay filesystems); it does not retroactively modify the earlier layer's contents.

Incorrect example:

```dockerfile
FROM alpine:3.20
COPY credentials.txt /root/credentials.txt
RUN use-credentials && rm -f /root/credentials.txt
```

The credentials file was written into the layer created by `COPY`. `rm` in a later layer removes the file from the final filesystem view, yet the bytes in the earlier layer can still be extracted if someone pulls the image and inspects its layers. Image history or cache can also retain related traces.

Another unsafe variant:

```dockerfile
RUN echo "$PRIVATE_TOKEN" > /tmp/token \
    && use-token /tmp/token \
    && rm -f /tmp/token
```

If all commands run in the same `RUN`, deleting the file before the instruction finishes may keep the file out of the layer's final filesystem snapshot, yet the secret can still leak via commands, shell traces, process lists, logs, caches, or command output. Do not use writing a secret to a temporary filesystem and deleting it as a protection measure.

Key rule: never put secrets into the build context, `COPY`, `ADD`, `ARG`, `ENV`, or commands capable of writing secrets to layers. Multi-stage builds do not automatically fix a secret that has already been written into an accessible layer or metadata.

### 5. Why Build Logs Are Not a Place for Secrets

Build logs are often stored in multiple places: developer terminals, CI job logs, build service logs, observability platforms, debug artifacts, and job histories. Logs may be shared with anyone authorized to read pipelines, downloaded for investigation, or kept under retention policies longer than anticipated.

Situations that easily expose secrets:

- `echo`, `printf`, or `cat` printing credentials to stdout/stderr.
- Shell enabling `set -x`, causing commands and expanded variable values to be printed.
- Package managers running in verbose mode and printing URLs with tokens or `.npmrc`/`settings.xml` contents.
- Scripts dumping the entire environment during debugging.
- Failed commands producing stack traces or error messages containing headers, URLs, or credentials.
- CI runners saving command lines, environment dumps, or uploaded logs.
- Build tools recording variable-expanded commands into history or metadata.

Unsafe example:

```bash
set -x
echo "Using token: $PACKAGE_TOKEN"
curl -H "Authorization: Bearer $PACKAGE_TOKEN" \
  https://packages.example.com/private
```

Do not enable tracing for sections handling secrets. Do not print values to confirm a secret was loaded; verify presence using non-sensitive information such as success/failure status or the secret identifier name.

CI masking is only a risk-reduction layer. It may fail to mask transformed, encoded, truncated, or split secrets, or secrets printed in stack traces or appearing in artifacts. Do not rely on masking to justify writing secrets to logs.

### 6. Build Context and Cache Must Also Be Protected

The Docker client or builder needs the build context to execute the Dockerfile. If the working directory contains `.env`, private keys, token files, or personal credentials that are not excluded, that data can be sent to the builder and included in caches or layers if an instruction copies the entire context.

Dangerous example:

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY . .
RUN npm ci && npm run build
```

If the context includes a `.npmrc` containing a token, that file can be copied into the layer. Add `.dockerignore` to exclude files that must not be sent into the build context:

```text
.git
.env
.env.*
*.pem
*.key
secrets/
.npmrc
settings.xml
```

Adjust the list to your project. If the build requires a private package configuration file, supply it via a BuildKit secret mount rather than copying the credential file into the context. `.dockerignore` is a preventive measure; it does not replace a secret manager and does not remove secrets already committed to Git or stored in other systems.

Build caches can be reused across builds and runners. If a secret is written into a layer, exported cache, or artifact, deleting the file in the final layer does not guarantee removing every copy. Design build commands so secrets are mounted only where needed and never copied into output.

### 7. Using BuildKit Secret Mounts for Build-Only Credentials

BuildKit provides secret mounts for a `RUN` instruction. The secret is supplied to a temporary filesystem while the instruction executes; it is not added to the image layer in the usual way simply by being mounted. Enable Dockerfile syntax supporting BuildKit:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS build
WORKDIR /app

COPY package.json package-lock.json ./
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci

COPY . .
RUN npm run build

FROM nginx:alpine AS runtime
COPY --from=build /app/dist /usr/share/nginx/html
```

Pass the secret at build time:

```bash
docker build \
  --secret id=npmrc,src=/secure/path/npmrc \
  -t web-app:1.0 .
```

BuildKit mounts the secret file at `/root/.npmrc` only during the `RUN npm ci` instruction. The file is not copied into the runtime stage. The `required=true` attribute requires the secret to be present; otherwise, the build fails instead of continuing with missing configuration.

Secret mounts support options like `target`, `uid`, `gid`, and `mode` to control placement and read permissions. Use a path readable only by the process needing credentials. After the instruction completes, the mount is removed from the build step environment.

Secret mounts do not stop scripts from printing secrets, copying the secret file to an output directory, or sending secrets to untrusted servers. Commands using secrets must still be written carefully, without shell tracing enabled and without writing credentials to logs/caches/artifacts.

### 8. Using SSH Mounts to Fetch Private Sources or Dependencies

If a build needs to clone a private repository, BuildKit supports SSH mounts to forward an SSH agent or key via mounting instead of `COPY`ing a private key into the image.

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20 AS source
RUN apk add --no-cache git openssh-client
RUN install -d -m 0700 /root/.ssh
RUN ssh-keyscan github.com >> /root/.ssh/known_hosts
RUN --mount=type=ssh \
    git clone git@github.com:example-org/private-library.git /src
```

Build with the SSH agent:

```bash
docker build --ssh default -t private-build:1.0 .
```

SSH mounts allow commands in the build step to use the forwarded agent without copying the private key into a layer. Supply only keys/agents with permissions for the required repository; do not use an agent holding more credentials than needed. `ssh-keyscan` in the example helps populate `known_hosts`, though in high-security environments you should verify host keys against a trusted source instead of blindly trusting freshly scanned data.

### 9. Distinguishing Build-Time Secrets and Runtime Secrets

Build secrets are needed only to produce the artifact, such as tokens to download private dependencies. Runtime secrets are needed by the application while the container is running, such as database passwords or API credentials. These two groups have different lifecycles and consumers.

| Characteristic | Build Secret | Runtime Secret |
|---|---|---|
| When needed | During one or a few build steps | While the workload is running |
| Examples | npm token, Maven repo credential, SSH agent | Database password, API key, TLS private key |
| Appropriate mechanism | BuildKit `RUN --mount=type=secret` or `--mount=type=ssh` | Secret manager, orchestrator secret, file mount, or workload identity |
| Should it be inside the image? | No | No |
| Lifecycle | Issued for build job and revoked/rotated per pipeline | Issued per workload, environment, and application lifecycle |

Do not reuse build secrets as runtime secrets merely because both access the same service. Build pipelines and production applications have separate responsibilities; issue separate credentials with narrow scope and appropriate lifetimes.

### 10. Providing Runtime Secrets as Files

Many applications support reading secrets from files, such as `/run/secrets/db_password`. This avoids putting values directly on the command line or in the Dockerfile.

With Docker Swarm, secrets are managed by Swarm and mounted into service tasks at `/run/secrets`:

```bash
printf '%s' "$DB_PASSWORD" | docker secret create db_password -

docker service create \
  --name orders-api \
  --secret db_password \
  my-company/orders-api:1.0
```

The application reads `/run/secrets/db_password`. Swarm manages secrets in the control plane and grants them to authorized tasks; protect manager nodes, cluster admin permissions, and backups. Never print secret file contents to logs.

With local Docker Compose, you can declare secrets from files:

```yaml
services:
  api:
    image: my-company/orders-api:1.0
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

```text
/run/secrets/db_password
```

In local Compose, file-backed secrets can be implemented via host bind mounts; encryption and management characteristics differ from Docker Swarm secrets. Do not assume every Compose mode offers the same security guarantees as Swarm or a dedicated secret manager. Protect host source files, access permissions, backups, and Docker daemon privileges.

If an application accepts only environment variables, you may need an adapter or entrypoint that reads the secret file and passes it into application configuration. Restrict printing the environment and never let values appear in logs. Prefer applications that directly support `_FILE` variables or secret file paths when available.

### 11. Kubernetes Secrets and External Secret Managers

Kubernetes has a `Secret` object to provide sensitive data to Pods as volumes or environment variables. Data in manifests is typically represented in Base64; Base64 is encoding, not encryption. Configure encryption at rest for the datastore, RBAC restricting Secret read permissions, etcd backup protection, and TLS for the API server.

Example mounting a Secret as a file:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: orders-db
type: Opaque
stringData:
  password: replace-with-secret-managed-value
---
apiVersion: v1
kind: Pod
metadata:
  name: orders-api
spec:
  containers:
    - name: api
      image: my-company/orders-api:1.0
      volumeMounts:
        - name: db-secret
          mountPath: /run/secrets/db
          readOnly: true
  volumes:
    - name: db-secret
      secret:
        secretName: orders-db
        defaultMode: 0400
```

The example above illustrates resource structure only; never commit real values into YAML or Git. In real systems, create Secrets from a secret manager or secure pipeline, restrict who can `get/list/watch` Secrets, and control namespace permissions.

With cloud secret managers, you can use workload identity, CSI drivers, or external secrets controllers to mount/sync secrets into workloads. Benefits include centralized secret management, rotation, and auditing; check caching, sync, refresh mechanisms, and when the application re-reads secrets upon value changes.

### 12. Why Multi-Stage Builds Do Not Automatically Protect Secrets

Multi-stage builds strip unnecessary toolchains and files from the runtime image, but they are not a mechanism for erasing history or secrets. If a secret is `COPY`ed or written into a layer during a build stage, that stage can still exist in the build cache, registry cache, or exported intermediate artifacts.

Unsafe example:

```dockerfile
FROM alpine:3.20 AS build
COPY private-key.pem /tmp/private-key.pem
RUN sign-artifact /tmp/private-key.pem \
    && rm -f /tmp/private-key.pem

FROM scratch AS runtime
COPY --from=build /out/app /app
```

The final runtime image does not receive the private key via `COPY --from`, yet the build stage's layers and cache can still contain the key. If the pipeline exports cache to a registry or shares builders, anyone with cache read access can reach the sensitive data. The solution is never putting keys into context/layers in the first place; use a signing service, KMS/HSM, or appropriate secret mount.

Multi-stage builds are an artifact-packaging technique. Secret management is a problem of identity, access control, distribution, rotation, auditing, and revocation. The two mechanisms complement each other but do not replace one another.

### 13. Secret-Passing Practices to Avoid

| Practice | Risk | Alternative |
|---|---|---|
| `ARG TOKEN=...` | Can appear in build metadata, history, provenance, or logs | BuildKit secret mount |
| `ENV PASSWORD=...` | Stored in image config and readable via inspect | Runtime secret manager or secret file mount |
| `COPY .env /app/.env` | Secret file enters build context/layer | `.dockerignore` and supply secrets at runtime |
| `COPY private-key.pem` then `rm` | Bytes remain in earlier layer/cache | KMS/HSM, signing service, or secret mount |
| `RUN echo "$TOKEN"` | Printed directly into build logs | Never print secrets; check non-sensitive status |
| `RUN set -x ...` | Shell trace can expose expanded values | Disable xtrace around secret handling |
| Putting tokens in URLs | URLs can appear in logs, proxies, or errors | Use credential helpers/headers via secret mounts; avoid logging |
| Writing secrets into artifacts/caches | Caches and artifacts are shared unintentionally | Use secrets only in required steps; inspect output |
| Sharing personal credentials for CI and production | Hard to audit, overly broad scope, hard to revoke independently | Dedicated service account/workload identity |

### 14. Secure Secret Handling Workflow During Builds

A build workflow can apply these steps:

1. **Identify dependencies needing authentication:** package registries, Git repositories, artifact stores, or signing services.
2. **Create a dedicated identity for build jobs:** short-lived tokens or workload identities with read access only to needed dependencies.
3. **Supply secrets via BuildKit:** use secret mounts or SSH mounts instead of passing via `ARG`/`ENV`.
4. **Limit instructions:** mount secrets only on `RUN` instructions that genuinely need credentials.
5. **Disable tracing and filter logs:** do not print environments, credentials, headers, or URLs containing tokens.
6. **Control outputs:** do not copy secrets into artifacts, caches, or image layers.
7. **Restrict cache access:** share build caches only with trusted builders/teams; do not export caches containing sensitive data.
8. **Revoke or expire credentials:** use tokens with appropriate TTLs and automated rotation.
9. **Inspect artifacts:** scan images/layers and check metadata to detect accidentally embedded secrets.

### 15. Runtime Secret Provisioning Workflow

For running workloads, apply this workflow:

1. **Create secrets in a centralized management system:** store values along with owner, purpose, and expiry metadata.
2. **Create an identity for the workload:** dedicated service account, cloud role, or workload identity.
3. **Grant least privilege:** allow reading only required secrets in the right namespace/project/environment.
4. **Mount or deliver via API:** prefer file mounts/secret volumes or secret manager SDKs.
5. **Restrict file permissions:** only the process user/group should be able to read the secret.
6. **Avoid logging:** never write secrets into startup logs, exceptions, metric labels, or tracing spans.
7. **Rotation:** update secrets on schedule and ensure the application supports safe reloads or controlled rollouts.
8. **Revocation:** remove permissions or credentials when workloads are replaced, compromise is suspected, or use ends.
9. **Auditing:** record which identity accessed which secret, when, and from which workload.

Secret rotation may require updating connection pools or restarting the application. Design applications to read secret files at startup or reload safely via supported mechanisms. Do not assume every secret volume updates immediately or that applications automatically re-read files when contents change.

### 16. Detecting and Responding When a Secret Is Exposed

If a secret has appeared in image layers, build logs, Git history, or caches, removing a Dockerfile line or deleting a file in a new commit is not enough to ensure the secret is revoked.

Response workflow:

1. **Revoke or rotate immediately:** invalidate the old token/password/key at the issuing system; prioritize preventing continued use of the credential.
2. **Determine scope:** inspect repositories, tags, digests, build jobs, caches, logs, artifacts, and where images were pulled.
3. **Restrict access:** lock down or reduce read permissions on affected logs/caches/images if needed.
4. **Re-release the artifact:** build a new image after removing the secret exposure path; inspect layers and metadata.
5. **Clean up copies per policy:** handle image tags, caches, artifacts, and logs containing the secret; preserve appropriate forensic evidence.
6. **Check for anomalous activity:** audit logs of registries, secret managers, package registries, and services accessed by the credential.
7. **Harden the pipeline:** add secret scanning, policies blocking sensitive `ARG`/`ENV`, log redaction, and short-lived credentials.

Credential revocation is the top priority because pulled images or logs may still have copies outside controlled systems. Deleting a tag from a registry does not guarantee all local copies or caches disappear.

### 17. Checklist for Controlling Secrets in the Container Lifecycle

- [ ] Do not pass passwords, tokens, or private keys via `ARG`.
- [ ] Do not bake secrets into `ENV` or image configuration.
- [ ] Do not `COPY` secret files into the build context/layers.
- [ ] `.dockerignore` excludes `.env`, keys, credentials, and secret directories unneeded for the build.
- [ ] Use BuildKit secret/SSH mounts for build steps needing authentication.
- [ ] Do not enable shell tracing or print the environment when handling secrets.
- [ ] Verify build commands do not copy secrets into artifacts or caches.
- [ ] Do not rely on deleting files in later layers or multi-stage builds to erase exposed secrets.
- [ ] Use a secret manager/orchestrator secret for runtime credentials.
- [ ] Create dedicated service accounts/workload identities with least privilege and short TTLs.
- [ ] Restrict read access to logs, caches, registries, and secret stores.
- [ ] Maintain rotation, revocation, auditing, and incident response procedures for exposed secrets.
- [ ] Scan images and inspect artifacts before release.

`ARG`, `ENV`, image layers, and build logs all serve building or configuring applications—they do not provide a secure lifecycle for secrets. Values passed into `ARG` can appear in metadata or logs; `ENV` is saved in image configuration; files written into layers can persist even if deleted in later layers; build logs can be stored and widely shared. Use BuildKit secret/SSH mounts for build-only credentials and secret managers or orchestrator secrets for runtime, combined with least privilege, rotation, and auditing so secrets are supplied only to the right workload at the right time.
