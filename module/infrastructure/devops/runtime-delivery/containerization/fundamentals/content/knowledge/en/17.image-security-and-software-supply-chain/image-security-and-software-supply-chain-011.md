# Lab: Detecting Secrets in Layers and Remediating via Revocation or Key Rotation

Secrets such as passwords, API tokens, private keys, registry credentials, or cloud access keys can slip into an image during the build process. A common mistake is copying a configuration file into an image to install dependencies, using secrets inside a `RUN` command, or deleting the file in a later layer assuming the data is gone. Container images are composed of immutable layers; deleting a file in a newer layer normally only hides it in the merged filesystem, while contents in the earlier layer remain inside the image and can be extracted.

Whenever a secret is detected in any layer, treat that credential as compromised. Deleting the file in the final layer or deleting a tag does not invalidate the secret. You must revoke or rotate the credential first, assess where the image and build artifacts were distributed, then rebuild a clean image from trusted sources, deploy the new build, and dispose of old copies according to registry/cache policies. This order prevents older image copies from continuing to use an active credential.

In the **Image Security and Software Supply Chain Fundamentals** chapter, learners study how to protect images, build pipelines, and artifacts throughout the release lifecycle. This content belongs to the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, where learners practice packaging, distributing, and running containers, managing networking, storage, resources, security, and the deployment lifecycle.

## 1. Where Can Secrets Appear Inside an Image?

An image typically consists of multiple layers. Each Dockerfile instruction can create a new filesystem layer or contribute to image metadata. Layers merge into a unified filesystem when a container runs.

Secrets can appear in many places:

- Files included in the build context and copied via `COPY` or `ADD` into the image.
- Temporary files created inside a `RUN` step to install packages or access private registries.
- Values passed via `ARG` and used during build commands.
- Values declared via `ENV` inside the Dockerfile.
- Shell history, logs, or debug files generated during the build.
- Config files, credential helpers, or tokens inside the build user's home directory.
- Intermediate artifacts or BuildKit caches.
- Metadata or build command history holding sensitive arguments.
- Intermediate stage image layers saved in caches or registries.

Risky Dockerfile example:

~~~dockerfile
FROM alpine:3.21
COPY .npmrc /root/.npmrc
RUN npm install
RUN rm -f /root/.npmrc
~~~

The `COPY` instruction puts `.npmrc` into one layer. The subsequent `RUN` creates a new layer marking the file deleted in the merged filesystem. The file's contents still exist in the prior layer. Anyone holding the image archive or registry pull access can extract the earlier layer and read the secret.

### 1.1. Why Deleting a File in a Later Layer Does Not Erase Earlier Layer Data

A layer is an immutable filesystem delta. When a file is deleted in a later layer, the image records a deletion marker (whiteout) so the merged filesystem hides that file. A whiteout does not rewrite the older tar layer or overwrite old bytes with zeros.

~~~text
Layer 1: COPY .npmrc /root/.npmrc
          └── file containing token saved inside layer

Layer 2: RUN rm -f /root/.npmrc
          └── deletion/whiteout entry recorded

Merged filesystem at runtime:
          └── /root/.npmrc no longer appears

Layers inside image:
          └── .npmrc data in Layer 1 can still be extracted
~~~

Consequently, inspecting only the final filesystem can miss secrets deleted in a later layer. Scanning must cover layer history or the image archive, not just the final directory tree.

### 1.2. Do Multi-Stage Builds Eliminate Secrets?

Multi-stage builds copy only selected artifacts from a build stage to a runtime stage. If a secret existed strictly in a stage omitted from the final image, it may stay out of the runtime image's layers. However, intermediate stages, caches, build logs, and builder artifacts can still retain the data.

Multi-stage builds do not replace secure secret injection. Use BuildKit secret mounts so secrets are supplied solely while a specific `RUN` instruction needs them, and audit the Dockerfile to ensure commands do not copy secrets into outputs or print them to logs.

## 2. Indicators of Secrets in Layers

Common indicators include:

- Files like `.env`, `.npmrc`, `.pypirc`, `settings.xml`, `credentials.json`, `id_rsa`, or `*.pem` appearing in the image.
- Dockerfiles containing `COPY .` or `ADD .` while the build context contains secret files.
- Dockerfiles using `ARG TOKEN`, `ARG PASSWORD`, or `ENV API_KEY`.
- `RUN` commands containing URLs with embedded usernames/passwords, `Authorization` headers, or tokens.
- Build logs printing full environment variables or config file contents.
- Files deleted in `RUN` steps after being `COPY`'d into a layer.
- Image history displaying commands containing authentication flags.
- Images built from CI workspaces containing credential helpers or mounted home directories.

Not every suspiciously named file holds a secret; conversely, tokens may sit in innocuously named files or metadata. Combine pattern matching, entropy checks, file-type inspection, layer history review, and manual checks in a secured environment.

## 3. Preparing for Safe Inspection

Before scanning:

1. Identify the suspected image repository, tag, and digest.
2. Record build timestamp, pipeline, commit, and builder that produced the image.
3. Store necessary evidence inside an access-restricted directory.
4. Never post raw secret values from scan outputs into tickets, chats, or public logs.
5. Use scanners with redaction enabled or output only filenames, secret types, and locations.
6. Never upload an image containing credentials to an external scanning service without authorization.
7. Restrict who can read image archives, build caches, and investigation reports.

If the secret may have been pushed to a registry or distributed externally, begin revocation immediately upon identifying the credential type. Do not delay revocation just to finish extracting the image.

## 4. Inspecting Image Metadata and History

### 4.1. Viewing Layer History

Command:

~~~bash
docker image history --no-trunc example/orders-api:1.0
~~~

History can reveal full build instructions, including strings interpolated into `RUN`. If a Dockerfile used `ARG` to inject a token into a command, the value may appear in history or related metadata. Not every secret surfaces in history; this is just one inspection source.

Do not screenshot or share raw output if it might contain credentials. Work inside access-controlled terminals and artifacts; in reports, document only secret type, path, layer, and impact scope.

### 4.2. Inspecting Image Configuration

Image configs can hold `ENV` variables, commands, entrypoints, and build history:

~~~bash
docker image inspect example/orders-api:1.0
~~~

Pay close attention to `Config.Env`, `Config.Cmd`, `Config.Entrypoint`, and history metadata. If a Dockerfile declares `ENV DATABASE_PASSWORD=...`, the value is stored in the image config and inherited by any container launched from that image.

Avoid dumping full configs into CI logs. When checking declared environment variables, run a controlled query and protect the output:

~~~bash
docker image inspect --format '{{json .Config.Env}}' example/orders-api:1.0
~~~

This command can print secrets directly if present in the image. Run only in a trusted investigative environment and never copy raw output into public reports.

## 5. Scanning Images with Secret Scanners

Secret scanners look for indicators such as known token patterns, private keys, passwords, or high-entropy strings. Results may include false positives and false negatives; verify credential type, location, and active usability.

### 5.1. Scanning an Image with Trivy

Example running Trivy's secret scanner only:

~~~bash
trivy image --scanners secret example/orders-api:1.0
~~~

You can combine it with other scan types if configured in the pipeline:

~~~bash
trivy image --scanners vuln,misconfig,secret example/orders-api:1.0
~~~

Verify your Trivy version and organizational scanner settings. Confirm which layers and files the image scan mode covers; never assume a scanner inspecting only the merged filesystem detects files deleted in later layers.

If the scanner supports redaction, enable it. Otherwise, safeguard output as confidential data, keep it out of broadly shared artifacts, and purge temporary copies per retention policy after investigation.

### 5.2. Scanning Source Code and Build Context

Scanning repositories before building catches secrets before they enter an image:

~~~bash
gitleaks dir --redact .
~~~

This sample command uses a Gitleaks version supporting the `dir` subcommand. Use your organization's chosen secret scanner. Ensure the scanner inspects files ignored by Git yet still sitting in the build context, because Docker `COPY` can bake untracked files into images.

Scanning Git history is also critical if a secret was ever committed and removed in a later commit. Deleting a file from the working tree or committing a removal does not erase data from Git history, forks, mirrors, or other people's clones.

### 5.3. Scanning Individual Layers

If an image scanner does not clearly inspect every layer, export the image archive and scan each layer individually:

~~~bash
docker save -o orders-api-image.tar example/orders-api:1.0
mkdir -p image-archive
tar -xf orders-api-image.tar -C image-archive
find image-archive -name layer.tar -print
~~~

Docker archives typically hold a manifest and `tar` layer files. Inspect each layer archive separately rather than extracting all layers overlaid into a final filesystem. A secret file might exist in an earlier layer and be whited out in a newer layer.

Example extracting one layer into a temporary directory:

~~~bash
mkdir -p layer-check
tar -xf path/to/layer.tar -C layer-check
gitleaks dir --redact layer-check
~~~

Repeat for each layer under inspection. In practice, automate this using a layer-aware image scanner or a script with controlled output. Never print raw secret file contents; log only path, layer index, finding type, and redacted fingerprint.

Image archives can hold an image's entire sensitive payload. Store them with restricted permissions and delete them per evidence-handling rules when finished.

### 5.4. Inspecting Build-Stage Layers and Caches

The final image does not necessarily contain every stage executed during the build. However, builder caches can retain intermediate layers, snapshots, and stage outputs. If a secret was ever `COPY`'d into any stage, audit builder caches, cache exports, remote caches, and related CI artifacts.

Do not scan only production tags. Identify intermediate images, dangling images, cache registries, build artifacts, and copies spawned by related pipelines.

## 6. Walkthrough: Remediating a Secret Found in a Layer

Suppose `example/orders-api:1.0` contains `/root/.config/registry` holding a registry token. The Dockerfile copied the file into the image and deleted it in a subsequent `RUN` step.

Workflow:

1. Record the image digest, tag, commit, pipeline, and layer containing the file.
2. Determine which registry owns the token, its owner, and its permissions.
3. Revoke the token or disable the old credential.
4. Issue a new least-privilege credential if the app/build still requires one.
5. Inspect registry access logs and anomalous activity since the time the secret could have leaked.
6. Fix the Dockerfile and build pipeline so secrets never enter layers.
7. Build a new image from verified base images and source code.
8. Rescan the new image, metadata, layers, and build artifacts.
9. Push the new image and deploy using the verified digest.
10. Dispose of old tags, manifests, caches, and image copies per policy.

### 6.1. Revoke Before Cleaning Up Images

While a token remains valid, anyone holding an old image copy can use it. Deleting a tag or deleting a file in a new image does not invalidate an exposed credential.

Revocation actions can include:

- Disabling or revoking old tokens at the issuing service.
- Revoking API keys or access keys at the cloud provider.
- Changing account or service account passwords.
- Revoking certificates and private keys per PKI procedures.
- Deleting or disabling exposed deploy keys, SSH keys, or signing keys.
- Invalidating refresh tokens and sessions if the credential grants persistent sessions.

If a token grants access across multiple repositories or environments, evaluate the full permission blast radius. Never merely swap a pipeline variable while the old token stays active.

### 6.2. Rotate Keys and Update Consumers

After revoking the old credential, issue a new credential with least privilege and appropriate lifetime. Update secret stores, CI variables, runtime secrets, deployments, and authorized consumers.

For private keys or certificates:

- Generate a new key pair in a trusted environment.
- Update corresponding certificate chains or public keys.
- Roll out new keys to consuming services.
- Revoke old certificates or drop associated trust per PKI procedures.
- Audit backups, artifacts, and workspaces for copies of the old private key.

Never reuse the exposed secret by renaming the file or shifting it to a different layer.

## 7. Fixing the Dockerfile to Keep Secrets Out of Layers

### 7.1. Avoid `ARG` and `ENV` for Secrets

Never pass secrets using `ARG` or `ENV`:

~~~dockerfile
ARG NPM_TOKEN
ENV NPM_TOKEN=$NPM_TOKEN
RUN npm install
~~~

`ARG` and `ENV` are not secret mechanisms. Values can persist in image metadata, history, build outputs, or be inherited by containers. Never use them for passwords, tokens, or private keys.

### 7.2. Use BuildKit Secret Mounts

BuildKit allows temporarily mounting secrets into a single `RUN` instruction:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS build
WORKDIR /app
COPY package*.json ./
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required \
    npm ci
COPY . .
RUN npm run build

FROM node:22-alpine AS runtime
WORKDIR /app
COPY --from=build /app/dist ./dist
CMD ["node", "dist/server.js"]
~~~

Build:

~~~bash
docker buildx build \
  --secret id=npmrc,src="$HOME/.npmrc" \
  -t example/orders-api:1.1 \
  .
~~~

The secret is mounted only during the `RUN` step and is not saved into the layer like a regular file. Still, build commands could explicitly copy the secret elsewhere, print it to logs, or embed it in artifacts. Review Dockerfiles and install scripts; a secret mount cannot stop a malicious script from exfiltrating a mounted secret.

### 7.3. Use SSH Mounts for Private Repositories

BuildKit supports SSH mounts so build commands use a provided SSH agent or key without `COPY`-ing private keys into the image:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS source
RUN apk add --no-cache git openssh-client
RUN --mount=type=ssh \
    git clone git@example.com:team/private-dependency.git /src
~~~

Build:

~~~bash
docker buildx build --ssh default -t example/private-build:1.0 .
~~~

Restrict SSH agents/keys to the exact build job and repositories needed. Audit scripts so they do not export keys or write sensitive data into layers.

### 7.4. Restrict Build Context Using `.dockerignore`

Exclude env files, credentials, and administrative directories from the build context if the Dockerfile does not need them:

~~~text
.git
.env
.env.*
*.pem
*.key
.npmrc
.pypirc
settings.xml
credentials.json
secrets/
id_rsa
id_ed25519
~~~

Tailor patterns to your project structure. If a build needs a secret-free sample configuration file, create a separate template and include it intentionally. `.dockerignore` prevents files from entering the build context; it does not remove files already inside old images or builder caches.

### 7.5. Use Multi-Stage Builds and Copy Only Required Artifacts

Multi-stage builds separate build environments from runtime:

~~~dockerfile
FROM golang:1.24 AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -o /out/orders ./cmd/orders

FROM gcr.io/distroless/static-debian12
COPY --from=build /out/orders /orders
USER 65532:65532
ENTRYPOINT ["/orders"]
~~~

Only required artifacts are copied into the final stage. This eliminates unnecessary toolchains and build files from the runtime image. If the build stage consumes secrets, you must still use secret mounts and audit caches; multi-stage builds do not shield secrets written into builder layers or logs.

## 8. Rebuilding a Clean Image

After fixing sources:

1. Remove secret references from Dockerfiles, scripts, and build contexts.
2. Verify `.dockerignore` and pipelines ensure secrets are never sent to builders.
3. Use BuildKit secret or SSH mounts if the build requires authentication.
4. Rebuild from trusted base images and a verified source commit.
5. Assign a new, unique tag for the fixed build.
6. Scan all layers and metadata for secrets.
7. Record the new digest and build provenance.
8. Deploy only the digest passing all checks.

Example:

~~~bash
docker buildx build \
  --no-cache \
  --secret id=npmrc,src="$HOME/.npmrc" \
  -t registry.example.com/team/orders-api:1.1.1 \
  --push \
  .
~~~

`--no-cache` forces the build not to reuse layer caches for normal build steps, yet does not purge entire builder caches or old remote caches. Secret mounts remain the proper way to inject credentials. Never treat `--no-cache` as a secret revocation measure.

### 8.1. Verifying the New Image

Inspect:

~~~bash
docker image history --no-trunc registry.example.com/team/orders-api:1.1.1
docker image inspect registry.example.com/team/orders-api:1.1.1
trivy image --scanners secret registry.example.com/team/orders-api:1.1.1
~~~

Run layer-aware scans if supported by your scanner; otherwise extract and scan each layer following the investigation workflow. Confirm no files, environment variables, build commands, or metadata retain the old secret.

Record the new image digest:

~~~bash
docker image inspect --format '{{index .RepoDigests 0}}' registry.example.com/team/orders-api:1.1.1
~~~

When pushing via a registry, verify the registry digest and deploy by digest to avoid unexpected tag moves.

## 9. Handling Old Images and Distributed Copies

When an older image held a secret, identify every location that could retain a copy:

- Primary registry and registry mirrors.
- Builder caches or remote build caches.
- Nodes/container hosts that pulled the image.
- CI artifacts, logs, and workspaces.
- Developer workstations, test machines, and staging environments.
- Registry backups or snapshot storage.
- Intermediate proxy/cache systems.
- Image archives saved inside tickets or artifact stores.

### 9.1. Tags, Manifests, and Blobs Are Distinct Objects

Deleting a tag usually removes only one reference to a manifest. The manifest can remain if another tag points to it. Layer blobs are reclaimed only when zero manifests reference them and the registry runs garbage collection per policy.

Even after a registry purges manifests and blobs, copies pulled onto nodes, caches, backups, or developer machines can persist. Deleting an image from a registry is not a secret revocation method.

### 9.2. Updating a Tag Does Not Ensure Every Consumer Uses the New Image

If deploying via mutable tags like `latest` or `1.0`, some nodes may hold the old image in cache. Update deployments to the new digest, roll out new containers, and verify every workload runs the approved digest.

Never push a new tag and assume running containers swap images on their own. Existing containers do not update layers when registry tags change.

### 9.3. Cleaning Caches and Artifacts

After rebuilding and rolling out:

- Purge old builder caches per policy after assessing impact.
- Delete remote caches that may hold sensitive intermediate layers.
- Handle CI artifacts, logs, and workspaces per retention rules.
- Delete or restrict old images in the registry per governance workflows.
- Run registry garbage collection per vendor guidance once manifests are unreferenced.
- Plan remediation for mirrors, backups, and offline nodes.

Never run sweeping prune commands on production hosts just to clear one image without evaluating impacts on other workloads. Prefer targeted registry and builder administration tools with before/after verification.

## 10. Investigating Secret Exposure Scope

After revoking or rotating credentials, evaluate anomalous activity across the exposure window:

- Determine when the secret first appeared in a layer or log.
- Identify the first push and subsequent tags/pulls if the registry keeps audit logs.
- Review accessing identities, IPs, timestamps, and repositories.
- Assess whether the credential granted read/write access, admin privileges, or multi-project scope.
- Check API activity, newly minted tokens, configuration edits, or data access.
- Assess whether the image was shared with partners, external runners, or outside environments.
- Audit Git history, caches, backups, and CI artifacts.

Never conclude a secret was unused solely because logs show nothing. Systems might lack full auditing or logs may have expired past retention. Document observability gaps in the incident report.

### 10.1. Actions by Secret Type

| Secret Type | Revocation / Rotation Action |
|---|---|
| User/service password | Change password, invalidate sessions, and review logins |
| API token | Revoke old token, issue new least-privilege token |
| Cloud access key | Disable/delete key, issue new credentials via IAM |
| Registry token | Revoke token, update CI credentials, and inspect pull/push audit logs |
| SSH private key | Remove corresponding public key from `authorized_keys` or trust systems; generate new pair |
| TLS private key/certificate | Replace key/certificate, revoke old certificate if appropriate |
| Signing key | Revoke key per trust workflow, audit signatures, and publish updated trust metadata |
| Database credential | Rotate password/user secret, inspect connections and account privileges |

For signing keys or CA private keys, impact can extend to the authenticity of numerous artifacts or certificates. Trigger dedicated incident response and PKI/key management workflows, inventory artifacts signed during the exposure window, and remediate trust per policy.

## 11. Incident Response Workflow Example

Suppose a scanner detects a private package registry token in layer 4 of `orders-api:1.0`. The `.npmrc` file was deleted in layer 6, yet still persists in layer 4.

~~~text
Detection
  |
  v
Record image digest, layer, build commit, and pipeline
  |
  v
Revoke old token at the package registry
  |
  v
Review audit logs and repository/token scope
  |
  v
Generate new read-only token scoped to required packages
  |
  v
Update Dockerfile to use BuildKit secret mount
  |
  v
Build new image, scan all layers and metadata
  |
  v
Push new digest and roll out workloads
  |
  v
Verify runtime runs the new digest
  |
  v
Dispose of old tags, manifests, caches, artifacts, and copies
  |
  v
Document evidence, root cause, and preventive controls
~~~

Priority goes to invalidating the potentially exposed credential, then fixing the build and deploying a clean image. Cleaning up old images handles residual data—it never substitutes for token revocation.

## 12. Preventing Secrets from Entering Build Pipelines

A secure pipeline controls source, context, builder, logs, caches, and registries:

- Scan for secrets pre-build and block commits containing credentials.
- Review Dockerfiles to catch `ARG`/`ENV` or `RUN` commands embedding secrets.
- Use BuildKit secret/SSH mounts instead of `COPY`-ing credentials.
- Use `.dockerignore` to exclude secret files from build contexts.
- Avoid running builds in home directories or workspaces holding unrelated credentials.
- Scope build tokens to least privilege with short lifetimes.
- Separate credentials used to fetch dependencies from credentials used to push images.
- Never print environment variables, config files, or sensitive command lines to logs.
- Secure remote caches and artifacts with registry-equivalent controls.
- Scan images by digest before publishing.
- Store SBOMs, provenance, and scan results bound to specific digests.
- Block mutable tags from bypassing release policy without verification.

### 12.1. Per-Step Build Secrets

A build step should receive only the exact secret needed for that task. For example, fetching private dependencies needs a read-only token for one registry—not cloud administrator keys or production database credentials.

In multi-stage builds, mount secrets strictly into the instruction needing them. Never set secrets in stage-wide `ENV` or pass them via build args inherited by subsequent commands.

### 12.2. Protecting Logs and Provenance

Build logs can capture expanded command variables or package manager output. Enable CI log masking, yet never rely on masking as absolute protection; encoded, split, or reformatted strings can slip past filters.

Provenance and build metadata trace sources, builders, and parameters. Never place secret values inside build arguments or metadata. Inspect provenance artifacts to verify no sensitive data leaked into them.

## 13. Common Misconceptions

| Misconception | Reality |
|---|---|
| Deleting a secret in the final layer is enough | Earlier layers can still retain the original data |
| Secret absent in running container means safe | Image archives can still contain old layers |
| Updating a tag deletes the old image | Tags are only pointers; manifests/blobs and copies may remain |
| Deleting the registry image revokes the token | Credentials stay active until explicitly revoked/rotated |
| `ARG` is safer than `ENV` | `ARG` can still leak via history, build commands, metadata, or caches |
| Multi-stage automatically scrubs all traces | Intermediate stages, caches, and logs can hold data |
| `.dockerignore` fixes an already-built image | It affects only the build context of future builds |
| Every image scanner inspects deleted layers | Verify whether your scanner checks all layers or only the merged filesystem |
| Secrets in a private registry need no remediation | Anyone with registry, mirror, cache, or artifact access can extract them |

## 14. Checklist When a Secret Is Detected in an Image

- Repository, tag, digest, layer index, and file/metadata path recorded.
- Credential type, owner, scope, and potential exposure window identified.
- Old credential revoked or disabled.
- New least-privilege credential issued if still needed.
- Audit logs and anomalous activity checked within observable limits.
- Registries, mirrors, nodes, caches, backups, and artifacts holding copies identified.
- Dockerfile, build scripts, and build context fixed.
- Secret mount or SSH mount adopted where builds require authentication.
- Secret files excluded from context via `.dockerignore`.
- New image built from trusted sources/base images.
- New image scanned across all layers and metadata.
- Deployed by new digest and verified on live workloads.
- Old tags, manifests, blobs, remote caches, and artifacts disposed of per policy.
- Evidence, root cause, and preventive actions documented.

## 15. CI/CD Prevention Checklist

- Secret scanner runs pre-build with release-blocking policies.
- Dockerfiles never use `ARG`/`ENV` to hold credentials.
- BuildKit secret/SSH mounts used for private dependencies.
- Build context minimized and `.dockerignore` reviewed.
- Build tokens are least-privilege, short-lived, and revocable.
- Build logs free of secrets and sensitive outputs.
- Builder caches and remote caches have proper access controls and retention.
- Images scanned by digest prior to push or promotion.
- Scan results and provenance bound to exact digests.
- Registry auditing and credential revocation procedures tested.
- Ownership assigned for tag/manifest/blob and cache lifecycle cleanup.

## 16. Concluding Principles

Any secret ever written to an image layer must be treated as compromised, even if deleted in a later layer and invisible in the final filesystem. Inspect Docker history, image configs, layer-aware scanners, and per-layer archives; protect scan outputs because those outputs themselves may contain sensitive details.

Upon discovery, revoke or disable credentials first, investigate unauthorized usage, and issue least-privilege replacements. Remediate build pipelines with BuildKit secret or SSH mounts, constrain build contexts, rebuild clean images, and deploy by verified digest. Finally, clean up old copies in registries, caches, artifacts, nodes, and backups per policy. Rebuilding and deleting images removes residual data; only revocation or key rotation renders old secrets invalid.
