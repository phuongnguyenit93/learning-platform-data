# Secrets Exposed via Image Layers, Metadata, and History

## 1. A Deleted Token Can Still Be Exposed

Imagine a development team needs access to a private package registry during an image build. A developer temporarily copies a file containing a token into the image, installs dependencies, and then deletes the file. When running the container, `ls` no longer shows the token and the Dockerfile author assumes the issue is resolved. However, a container image does not behave like an in-place mutable directory: a step that adds a file can create an **immutable filesystem layer**; a later deletion step merely hides the file in the merged filesystem while the earlier layer retains the bytes.

*Insecure* example (illustrates the flaw only; **never reproduce with real credentials**):

~~~dockerfile
FROM alpine:3.20
COPY private-credential.txt /tmp/private-credential.txt
RUN ./install-private-dependency.sh
RUN rm -f /tmp/private-credential.txt
~~~

Beyond layers, secrets can leave traces in:

- **Image configuration:** `ENV`, `LABEL`, commands, and metadata fields.
- **Image history:** descriptions of build steps, sometimes containing arguments or values injected during the build.
- **Build context and intermediate artifacts:** source trees, temporary files, package manager caches, and builder caches.
- **CI/CD and provenance:** command lines, logs, build parameters, or attestations depending on configuration.
- **Registries and copies:** blobs, pulled images, mirrors, backups, and exported tar archives.

Therefore, the question is not just "is the secret still in the container at runtime?" but **"who can access every copy of the secret across the entire build–publish–run path?"**

Within the **Secrets Management** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module, this lesson clarifies leak sources through image layers, metadata, and history; proper use of secret mounts; pre-release checks; and incident response procedures when credentials have entered an artifact. It connects directly with image security, SBOMs, registries, Linux privileges, Pod/Kubernetes policies, runtime monitoring, and incident response.

### Learning Objectives

After this lesson, learners can:

1. Distinguish a secret in source/build context, image layers, config/history, caches, and runtime.
2. Explain why `COPY` followed by `RUN rm` does not revoke a secret from an already-created layer.
3. Identify risks with `ARG`, `ENV`, `LABEL`, `RUN` commands, URLs with credentials, and logs.
4. Inspect metadata with `docker image inspect` and `docker image history` and accurately understand their limitations.
5. Use `.dockerignore`, multi-stage builds, BuildKit secret/SSH mounts, and CI secret scoping to reduce risk.
6. Design secret scanning covering image layers and history, not only the final filesystem.
7. Complete three lab exercises using only **inactive synthetic data**, without pushing images to a registry.
8. Build a runbook to rotate/revoke, quarantine digests, rebuild cleanly, and assess unrecovered copies.

## 2. Which Secrets Are Especially Dangerous When Baked Into an Image?

A **secret** is data whose possession can grant access, prove identity, decrypt data, or disclose sensitive information. Secrets include:

| Type | Examples | What Can Happen if Exposed? |
|---|---|---|
| API token | Token calling payment/cloud APIs | Unauthorized API calls or data exfiltration |
| Registry credential | Private package/container registry account or token | Pull/push images, tamper with packages, or read private artifacts |
| Private key | SSH, TLS, service signing key | Impersonate services, connect to systems, forge signatures |
| Database password | Application account or backup user | Read/modify data if network and permission conditions allow |
| Kubernetes credential | kubeconfig, service-account token | Access the Kubernetes API per granted RBAC |
| Cloud credentials | Access keys or workload identity tokens | Access resources per IAM scope |
| Encryption material | Data encryption keys, key-encryption keys | Decrypt data if related factors are also exposed |
| Session secret | JWT signing secret, cookie signing key | Forge tokens or sessions within application scope |
| Non-credential sensitive data | PII, customer dumps, private documents | Data confidentiality breach and legal/compliance violations |

Not every token-like string is a real credential; a lab placeholder can be harmless. However, **never validate a suspected token by attempting to log into production systems**. When suspicious data is discovered, follow an authorized verification workflow and avoid printing full raw values.

### 2.1. Secrets Have Their Own Lifecycle

A secret moves through states:

~~~text
Create/provision
  → store in secret manager
  → distribute to authorized workload/build step
  → use within required scope
  → rotate/revoke
  → retire copies and end retention
~~~

When a secret is baked into an image, a copy becomes release data tied to the **image lifecycle**—which is usually much longer than the secret's intended use. Images may be cached, backed up, mirrored, or kept for rollback. Consequently, **the secret lifecycle and artifact lifecycle become improperly coupled**, driving up revocation cost.

### 2.2. Secret Scope Determines Blast Radius

A read-only token scoped to pulling a single private package differs greatly from a token able to push to all images or administer a cluster. Still, neither belongs inside an image. Attributes to record:

- Owner, issuer, and credential type.
- Allowed permissions (actions, repository/bucket/namespace).
- Lifetime, rotation/revocation capability, audience/IP restrictions.
- Systems reachable with that credential.
- Which applications and builders genuinely need it.
- Usage trails and anomaly detection capability.

Defense principle: **least privilege + short lifetime + dedicated per-task identity + auditing**. A build token should not hold production deploy permissions unless necessary.

## 3. What OCI Images Store: Layers, Config, Manifests, and History

### 3.1. An Image Is Not a Single Directory

An OCI image can be represented by a manifest (or an image index for multiple platforms), an image configuration, and filesystem layer blobs.

~~~mermaid
flowchart TB
  T["Mutable tag"] --> IDX["OCI index or manifest"]
  IDX --> M["Platform manifest"]
  M --> C["Image config: Env, Labels, User, Cmd, history"]
  M --> A["Layer A: base filesystem"]
  M --> B["Layer B: add file"]
  M --> D["Layer C: delete/overwrite path"]
  A --> R["Merged container rootfs"]
  B --> R
  D --> R
  R --> W["Runtime writable layer / mounts"]
~~~

Referencing by **digest** identifies an object with exact content, but does not prove the content is free of credentials or from a trusted publisher. An image index digest can differ from each child platform manifest digest. When scoping an incident, record the **repository, index/manifest digest, platform, and referencing tags**.

### 3.2. Three Storage Areas to Analyze Separately

| Area | Contents That May Be Retained | How to Inspect |
|---|---|---|
| Filesystem layers | Files, packages, configs, binaries, data deleted in later layers | Inspect/export layers with authorized tools |
| Image config | Environment, labels, entrypoint, command, default user, and history | `docker image inspect`; OCI config |
| Registry/image references | Manifest/index, blobs, and tag-to-digest mappings | Registry API/CLI, inventory, and audit |

Some history entries **do not create a filesystem layer** (for example, metadata instructions), so the number of history lines does not necessarily equal the number of filesystem blobs. Conversely, a blob can contain files even when history is squashed or abbreviated.

### 3.3. Image Distribution Blobs Differ From Diff IDs

An image manifest typically references digests of **compressed layer blobs**. The image config can contain `rootfs.diff_ids`, which are digests of **uncompressed** diff layers. Do not compare the two digest types and conclude tampering occurred when they differ. During incident response, know which object type your tool returns.

### 3.4. The Runtime Layer Does Not Automatically Become an Image

Files written by an application while a container runs typically reside in the writable container layer or a mounted volume, **leaving the original image manifest unchanged**. However, committing container state into an artifact, taking runtime backups, or copying files into a rebuild can carry runtime data elsewhere. Properly distinguish:

- **Build-time secret leak:** data enters the image/CI/cache during build.
- **Runtime secret leak:** data is provided to the process after deployment and gets written to logs, core dumps, or writable storage.

Both incidents can happen simultaneously, but their investigation paths and affected copies differ.

## 4. Why Deleting a File in a New Layer Does Not Erase Old Layer Bytes

### 4.1. Per-Change Overlay Model

Suppose a build executes these steps:

~~~text
Layer 1: create /opt/app/
Layer 2: COPY /opt/app/config-with-token.json
Layer 3: RUN rm /opt/app/config-with-token.json

Final merged rootfs: config-with-token.json path is absent
Layer 2 blob: may still contain the contents of config-with-token.json
Layer 3 blob: records the deletion/whiteout of the path
~~~

In tar-based OCI filesystem layers, a **whiteout** represents deleting or obscuring an object from a lower layer. Logical example:

~~~text
# Not paths to create manually in a lab:
opt/app/config-with-token.json
opt/app/.wh.config-with-token.json
~~~

A whiteout removes the path from the merged filesystem view; it **does not rewrite the earlier layer's blob**. Anyone able to pull the image layers with suitable inspection tools can read the bytes of the older layer.

### 4.2. Dockerfile Anti-Patterns

~~~dockerfile
# WRONG: copying a credential and deleting it in a later step.
FROM alpine:3.20
COPY deploy-identity.json /tmp/deploy-identity.json
RUN /usr/local/bin/private-package-install
RUN rm /tmp/deploy-identity.json
~~~

~~~dockerfile
# WRONG: using two RUN instructions to write and delete a file; string below is a fake marker.
FROM alpine:3.20
RUN printf 'FAKE_LAB_MARKER_NOT_A_SECRET\n' > /tmp/marker.txt
RUN rm /tmp/marker.txt
~~~

~~~dockerfile
# WRONG: overwriting with a clean file in a later layer does not erase the original bytes.
FROM alpine:3.20
COPY old-config-with-credentials.yaml /etc/app/config.yaml
COPY new-public-config.yaml /etc/app/config.yaml
~~~

### 4.3. Is Writing and Deleting in a Single RUN Safe?

When a temporary file is created and deleted within the **same `RUN`** instruction, the resulting layer diff might not contain that file, unlike deleting it in a subsequent `RUN` layer. However, this **does not make it a secret management mechanism**:

- A command line containing a literal can persist in the Dockerfile, history, or logs.
- Build tools may write files into caches, other directories, or output artifacts.
- CI workspaces and network requests remain exposure points.
- The file may already have existed in the **build context** or Git.

Therefore, never pass real tokens via `echo TOKEN > /tmp/file && rm /tmp/file`. Use secret mechanisms designed for builds.

### 4.4. Squashing/Flattening Cannot Recall All Copies

A properly executed flatten/squash operation can produce a **new artifact** whose chain no longer references the blob containing the old file. However, it **does not**:

- Delete old images or layer blobs already pushed, mirrored, or pulled.
- Erase Git commits, CI logs, build caches, or backups.
- Invalidate credentials that have already been accessed.
- Guarantee the new artifact's image config, build history, or attestations contain no leaked data.

When real credential exposure is suspected, prioritize **rotate/revoke**, then rebuild cleanly and handle old artifacts per procedure. Squashing cannot replace these steps.

## 5. Secrets Retained in Image Configuration

Even without creating a file, a single Dockerfile metadata instruction can expose sensitive values.

### 5.1. ENV

~~~dockerfile
# NEVER do this with real credentials:
FROM alpine:3.20
ENV API_TOKEN=FAKE_LAB_VALUE_NOT_VALID
CMD ["sh"]
~~~

`ENV` is part of the image configuration. A value declared here can be read via `docker image inspect` and passed into the process environment at container runtime unless overridden. It is the right choice for **non-sensitive configuration**, not for storing passwords.

Example metadata inspection command:

~~~bash
# IMAGE_REF must be a lab image or an image you are authorized to audit.
docker image inspect IMAGE_REF --format '{{json .Config.Env}}'
~~~

Output from a real image could contain misconfigured credentials; run this only in an authorized audit environment. **Do not paste raw output into public tickets or unrestricted CI logs.**

### 5.2. LABEL

~~~dockerfile
# Use only public metadata, never tokens:
LABEL org.opencontainers.image.title="example-service"
LABEL org.opencontainers.image.description="demo-runtime"
~~~

Labels are useful for owners, versions, build sources, and governance, yet anyone authorized to inspect the image can read them. Do not place private keys, session secrets, tokens, cookies, or URLs containing usernames/passwords into labels.

### 5.3. CMD, ENTRYPOINT, HEALTHCHECK, and URLs Containing Credentials

Metadata instructions can store command arguments; a command embedding a literal credential to call an endpoint is visible to anyone inspecting the image. If a runtime value is required, design the app to read from a secret manager or restricted mount rather than **hardcoding literals into commands**. For `HEALTHCHECK`, avoid embedding tokens inside hardcoded URLs or HTTP headers in the Dockerfile.

## 6. ARG, Build Parameters, and History: Understanding the Limits

### 6.1. ARG Is a Build-Time Input, Not a Secret Channel

~~~dockerfile
# DO NOT pass real secrets this way:
FROM alpine:3.20
ARG PACKAGE_TOKEN
RUN test -n "$PACKAGE_TOKEN"
~~~

`ARG` has a different lifecycle and semantics than `ENV`, but **provides no security guarantee for its value**. Depending on the builder, Dockerfile, history format, and provenance configuration, the value or usage of an argument can appear in:

- Build commands or cache metadata.
- History/metadata and provenance/attestations in applicable modes.
- CLI invocations, CI logs, and troubleshooting output.
- Files written by scripts or built artifacts.

Do not claim that **every** `ARG` is always embedded verbatim into the final image: visibility depends on usage and builder behavior. The correct rule is **never use `ARG` for real credentials**.

### 6.2. Avoid Passing Tokens on the Command Line

Commands like:

~~~bash
# Do not run: anti-pattern example.
docker build --build-arg PACKAGE_TOKEN=REAL_TOKEN_HERE .
~~~

can leave values in shell history, process command lines, CI logs, or build metadata. In particular, never type real credentials into recorded terminals, shared logs, or task tickets.

### 6.3. RUN Commands and URLs Containing Username/Password

~~~dockerfile
# Wrong: username/password in a URL or command literal.
FROM alpine:3.20
RUN wget 'https://user:FAKE_PASSWORD@example.invalid/private.tgz' -O /tmp/pkg
~~~

Even when the URL is synthetic, this pattern shows where values persist in source, history, and logs. For private dependencies, use build secrets, SSH forwarding, or short-lived identities and verify registry/host keys.

### 6.4. CreatedBy and empty_layer

History in OCI image config can contain entries such as:

~~~json
{
  "history": [
    {"created_by": "RUN apk add --no-cache ca-certificates"},
    {"created_by": "ENV APP_MODE=prod", "empty_layer": true},
    {"created_by": "COPY service /service"}
  ]
}
~~~

This example illustrates schema only. `empty_layer: true` indicates the step did not contribute a filesystem diff, yet **that step's metadata may still persist**. This explains why "no file" does not mean "no trace left behind."

## 7. What Can Image History Reveal?

### 7.1. Inspecting History

~~~bash
docker image history --no-trunc IMAGE_REF
~~~

An auditor can spot:

- `RUN` commands fetching data from private repositories.
- Internal paths of builders or source trees.
- Misplaced build arguments.
- Secret variable names or URLs containing credentials.
- Suspicious copy-then-delete file sequences.

**However, history is not complete proof.** A binary or data dump can exist inside a layer without history recording its contents. Builders also optimize or format `CreatedBy` differently. Combine **filesystem/layer-aware secret scanning** with config inspection.

### 7.2. Common Inspect Commands

~~~bash
docker image inspect IMAGE_REF --format '{{json .Config.Env}}'
docker image inspect IMAGE_REF --format '{{json .Config.Labels}}'
docker image inspect IMAGE_REF --format '{{json .Config.Cmd}}'
docker image inspect IMAGE_REF --format '{{json .Config.Entrypoint}}'
docker image inspect IMAGE_REF --format '{{json .RootFS.Layers}}'
~~~

In reports, avoid exposing `Env` values suspected of being credentials. Record the field/scope, a safe fingerprint, and the image digest instead. Ensure the operator is authorized to access the image and audit outputs.

### 7.3. "Clean History" Does Not Prove Absence of Secrets

A program might embed a token into a compiled binary, a package manager might write `.npmrc` to a cache file, or a base image might carry sensitive files with abbreviated history. Grep-ing history for `TOKEN=` cannot catch these cases.

Defense requires:

1. Scanning repositories and Git history per policy.
2. Verifying build context and ignore rules.
3. Scanning config and history.
4. Scanning the final filesystem and historical layers as needed.
5. Reviewing builder caches, CI logs, artifacts, and provenance.
6. Controlling image pull permissions in the registry.

## 8. Build Context and .dockerignore: Stopping Leaks Before COPY

### 8.1. COPY . . Can Package Unintended Files

~~~dockerfile
FROM alpine:3.20
WORKDIR /app
COPY . .
~~~

If the context includes `.env`, `.git`, data backups, or private keys, they can become files inside an image layer. Deleting them in a subsequent layer is insufficient. Use `.dockerignore` and selective `COPY`:

~~~dockerignore
.git
.env
.env.*
**/.env
**/.env.*
**/*.key
**/*.p12
**/*.pfx
**/.npmrc
**/.aws
**/.kube
**/*.tfstate
**/*.tfstate.*
secrets/
backups/
~~~

This is a **starter template**; rules must be tested against your exact builder, context root, and Dockerfile-specific ignore files. Do not copy it verbatim if your project has legitimate artifacts that match these patterns. For highly sensitive material, **not storing it inside the build directory at all** is stronger defense than relying on ignore rules alone.

### 8.2. .gitignore Does Not Serve the Same Function

`.gitignore` controls Git's behavior for untracked files; it is **not** a filter for the Docker build context. A `.env.local` file ignored by Git yet present on a developer's machine can still enter a local Docker context unless excluded by `.dockerignore`.

### 8.3. Not All Build Inputs Come From the Default Context

BuildKit supports named contexts, remote Git/tar contexts, secret/SSH mounts, network downloads, and outputs from other stages. The default context's `.dockerignore` **does not automatically protect other input sources**. For every input, track its owner, source, granted credentials, retention, and allowed outputs.

### 8.4. When a File Has Already Entered an Image

Adding `.dockerignore` only prevents **future builds** from including matching files; it does not remove bytes from existing image digests, caches, CI workspaces, Git servers, or registry mirrors. If the file held a real credential, rotation/revocation and investigation are still mandatory.

## 9. Multi-Stage Builds: Necessary, Not a Secret Vault

### 9.1. Builder Stage vs. Final Stage

~~~mermaid
flowchart LR
  G["Source + build context"] --> B["Builder stage"]
  S["Ephemeral secret mount"] -.-> B
  B --> O["Controlled output"]
  O --> F["Final runtime stage"]
  B -.-> K["Builder cache / CI logs"]
  F --> I["Final OCI image"]
~~~

Multi-stage builds can keep compilers, package managers, and the entire builder filesystem out of the final image. However:

- Builder stages may persist in local or remote caches.
- Private dependencies or temporary files can enter build outputs if scripts are flawed.
- Source contexts, Git repositories, and CI logs remain exposure surfaces.
- Build secrets copied or echoed inside a stage are not protected merely by adding `FROM ... AS final`.

### 9.2. Architectural Pattern

~~~dockerfile
# TEMPLATE; replace placeholder digests with verified digests and project paths.
# syntax=docker/dockerfile:1
FROM example.registry/approved/builder:release@sha256:<VERIFIED_BUILDER_DIGEST> AS build
WORKDIR /src
COPY manifest.lock ./
COPY src/ ./src/
RUN --mount=type=secret,id=private_package_token,required=true \
    ./build-with-approved-dependency-script.sh

FROM example.registry/approved/runtime:release@sha256:<VERIFIED_RUNTIME_DIGEST> AS final
COPY --from=build /src/out/app /app
USER 10001:10001
ENTRYPOINT ["/app"]
~~~

**This is a pseudotemplate, not runnable verbatim:** registry/digest, script, manifest, and artifacts are placeholders. The key point is that the secret is provided **only to the step that needs it**, and only verified artifacts are copied to `final`. The script itself remains responsible for not writing secrets to outputs, caches, or logs.

### 9.3. Separate Build Permissions From Deploy Permissions

A build job that needs to pull private dependencies does not necessarily need production push or cluster admin permissions. Provision two separate identities/credentials with scoped audience, permissions, and lifetime. A secret exposed inside a builder must never automatically enable takeover of the entire pipeline.

## 10. BuildKit Secret Mounts: The Appropriate Path for Build Secrets

### 10.1. How Secret Mounts Work

With a supported Dockerfile frontend and BuildKit:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20
RUN --mount=type=secret,id=demo_token,required=true \
    test -s /run/secrets/demo_token
CMD ["sh"]
~~~

The secret is exposed within the scope of that `RUN` step via a mount. **Mounting a secret does not automatically bake the file's contents into an exported filesystem layer.** Use this for build operations requiring credentials instead of `COPY`ing credential files or passing `ARG`.

With a mock file on the host:

~~~bash
docker build \
  --secret id=demo_token,src=/path/to/FAKE_LAB_FILE \
  -t local/secret-mount-demo:lab .
~~~

This is a syntax pattern only: the source file must exist and contain only a synthetic marker. Ensure the build actually uses BuildKit and the appropriate frontend.

### 10.2. Secret Mounts Cannot Stop Malicious Commands

A script executing inside `RUN` can still:

- `cp` the secret into a path inside the layer.
- `echo` the secret to stdout/stderr.
- Embed the token into a compiled binary.
- Write it into a package manager cache or other artifact.
- Exfiltrate the secret over the network to an external endpoint.

Therefore, never claim "using `--mount=type=secret` makes leaks impossible." Audit build scripts, network egress, build environments, caches, and outputs.

### 10.3. Secret Mounts vs. Cache Mounts

| Mount Type | Purpose | Traces to Watch For |
|---|---|---|
| `type=secret` | Provides sensitive content temporarily to a build step | Commands can still copy, log, or exfiltrate it |
| `type=ssh` | Forwards SSH agent/socket/connection per policy | Must verify host keys and Git source; build steps can abuse agent privileges |
| `type=cache` | Reuses package caches/build outputs | Persists across builds; never use to store tokens |
| `type=bind` during build | Exposes source data per build permissions/config | Mounted data can be copied by build steps if uncontrolled |

Build secrets should follow **least privilege in lifetime and identity**; never grant a long-lived, highly privileged token just to download one package.

## 11. SSH Mounts, Package Registries, and Host Trust

### 11.1. Private Git Dependency Scenario

If a build must fetch source from a private Git repository, builder-supported SSH forwarding is generally safer than `COPY ~/.ssh/id_ed25519` into the build context. Still, ensure:

- Read-only access scoped to the exact repo, not the entire Git organization.
- Host key/trust verification to prevent connecting to a spoofed server.
- Egress restrictions limited to approved Git hosts.
- No logging of private keys, `SSH_AUTH_SOCK` details, or agent contents.
- SSH mounts are not exposed to unnecessary `RUN` commands.

### 11.2. Package Managers Can Leave Tokens in Caches

Even when a secret mount supplies temporary configuration, tools such as npm, pip, Maven, NuGet, or Git can persist URLs, auth config, or diagnostics into files:

| Source | Example Risk Locations | Mitigation |
|---|---|---|
| npm | `.npmrc`, cache, verbose logs | Secret mount, scoped npm config, never copy auth files |
| pip | pip config, URLs in logs/cache | Short-lived credentials, trusted index, inspect cache |
| Maven/Gradle | settings credentials, caches, logs | Secret mount for settings, suppress sensitive logs |
| Git | Remote URLs, credential helper config, clone diagnostics | SSH mount, passwordless URLs, verify host keys |
| curl/wget | URLs containing userinfo, verbose headers | Never put tokens in command literals, avoid verbose logs |

Each package manager has its own semantics. Do not rely on a generic assumption that "the command succeeded" means no credential was left behind.

### 11.3. Test Both Outputs and Intermediate Caches

A build might produce a valid binary while inadvertently embedding a private registry URL or token inside source maps, debug symbols, or resource files. Inspect:

1. The final artifact filesystem.
2. Analyzable layers.
3. History and config.
4. Builder/cache exports, especially when using remote caches.
5. Related logs and provenance evidence.

## 12. Caches, CI Logs, and Provenance Are Separate Copies

### 12.1. Build Caches

BuildKit and other builders retain intermediate layers, cache mounts, and metadata to speed up builds. A flawed earlier build that copied a credential can leave data in the cache **even after the Dockerfile has been fixed**.

Remote caches exported to a registry or external storage may be imported by multiple jobs depending on IAM and cache mode. Therefore:

- Do not grant untrusted users/teams shared read access to a cache namespace.
- Do not grant cache write permissions to actors who could poison the pipeline.
- Configure retention/TTLs and controlled cleanup.
- During an incident, locate affected caches by builder, project, and time range; do not blindly prune an entire shared host before inventorying.

### 12.2. CI/CD Logs

Tokens can leak via:

- Shell `set -x` or verbose commands.
- Build scripts printing the entire environment.
- Error messages printing HTTP URLs or headers.
- Package manager debug output.
- Test artifacts, error reports, or attachments.

CI secret masking **is not an absolute guarantee**: tokens may be encoded, split, embedded in URLs, or formatted in ways the masker misses. Avoid printing sensitive values to logs in the first place.

### 12.3. Provenance and SBOMs

Provenance records build inputs, builder identity, and source; an SBOM lists software components. However:

- Attestations can record build invocations, parameters, or source paths depending on mode and builder.
- An SBOM can reveal dependency/path details, yet **is not a tool to detect all secrets**.
- A signed artifact can still contain a real credential; a signature proves origin/identity under a trust policy, not that the contents are secret-free.

Inspect attestation contents and viewer permissions before publishing; bind SBOMs and provenance to the **exact output digest**.

### 12.4. Building a New Image Does Not Remove the Old Image

Suppose a CI job pushes an image containing a credential, then builds a clean version under the same tag. Even though the tag now points to the new image, the old digest can still reside in the registry, builder caches, local nodes, or mirrors. Revocation must be tracked by digest and copies, not solely by tag name.

## 13. Who Can Read Secrets in a Published Image?

### 13.1. Pull Access Exposes More Than the Running Rootfs

Any account with permission to pull an OCI image can use tools to fetch and inspect the manifests and layer blobs distributed by the registry. They do not need to run the image or have root on a host to read data baked into an image.

Therefore, **"running a container as non-root/rootless" does not prevent someone with pull access from inspecting layers**. These are two separate protective layers:

- User namespaces, seccomp, capabilities, LSMs: reduce runtime privileges and behavior.
- Registry IAM, image content policies, and scanning: govern who can download artifacts and what data resides inside them.

### 13.2. Copies and Lifecycle

~~~mermaid
flowchart TD
  I["Image with secret in layer/config"] --> R["Primary registry"]
  R --> K["Kubernetes nodes / image cache"]
  R --> M["Registry mirror / pull-through cache"]
  R --> D["Developer machines"]
  R --> X["CI artifacts / exported tars"]
  M --> B["Backups / retention"]
  D --> O["Offline copies"]
~~~

You cannot tell exactly who pulled a digest simply by looking at the current image in a registry. Collect:

- Registry access/audit logs and log retention settings.
- CI/CD build/push/pull events.
- Inventory of `imageID`s and manifests currently used across clusters.
- Mirror/replica/backup policies.
- Read permissions on caches, artifact stores, and developer endpoints.

### 13.3. Deleting Tags, Digests, and Garbage Collection

Registries typically manage manifests and blobs that may be shared across multiple references. **Deleting a tag does not necessarily delete the manifest or blobs:** other references may remain, or garbage collection may not have run. Deletion/GC behavior varies by registry, version, and policy; mirrors and offline copies also require separate handling.

Even after confirming artifact deletion from organization-controlled systems, **credentials must be revoked** because you cannot prove every external copy has vanished.

## 14. Secret Leak Checks Must Cover the Right Surface

### 14.1. Not Every Scanner Inspects Every Layer

One tool may extract an image into its **final filesystem** and search visible files for secret-like strings. Another inspects **all filesystem layer tars** (including files hidden by whiteouts in later layers), while a third checks only image config/history.

| Method | What It Can Detect | Blind Spots |
|---|---|---|
| Source/Git secret scan | Committed credentials, Git history, and current scanned files | Build-time downloads, base images, registry caches |
| Dockerfile policy/lint | Broad `COPY`, suspicious `ARG`/`ENV`, commands with sensitive URLs | Binaries or benignly named files containing tokens |
| Final rootfs secret scan | Files still present after merging layers | Files removed via whiteout in later layers |
| **Layer-aware secret scan** | Files/tokens inside intermediate filesystem diffs | CI logs, image config, artifacts outside scan scope |
| Image config/history audit | `Env`, `Labels`, `CreatedBy`, build commands | Data inside layer files or remote caches |
| Builder/CI artifact audit | Caches, generated files, debug logs, attestations | Copies on developer machines or external registry mirrors |
| CVE scan | Dependencies with known advisories | Not designed to detect API tokens or private keys |
| SBOM | Inventory of packages/components | Does not prove an image is secret-free |

A "no findings" result is meaningful **only within the scope and point in time scanned**. Administrators should record the scanner, version, rule set, timestamp, digest/platform, and which surfaces were actually inspected.

### 14.2. False Negative Risks

- Tokens without widely recognized formats.
- Secrets that are split, encoded, compressed, or embedded inside binaries.
- Scanners that do not unpack nested archives or inspect only one platform.
- Base images containing vendor-copied files untracked by tooling.
- Credentials appearing only in build caches or CI logs, absent from the final image.
- Files that once existed but were deleted via whiteouts, thus missing from the merged rootfs.

A single regular expression cannot solve this. When real suspicion arises, combine source tracing, file lineage, audit logs, and credential rotation.

### 14.3. False Positives and Safe Handling

A string like `FAKE_LAB_VALUE_NOT_VALID` may trigger a detector even though no system accepts it. During triage:

1. Record the rule type and file/layer/config location—**never reprint the full raw value**.
2. Contact the secret owner or authorized party per procedure.
3. Verify credential existence/validity via an authorized inventory or secret manager—never test by trying to "log in to see if it works."
4. Assess publication scope and remediation actions.
5. Record verified false positives or accepted risks with evidence and a review date.

### 14.4. Multi-Architecture Scope for Secret Scanning

An image reference can point to an OCI image index containing `linux/amd64` and `linux/arm64`, each with distinct layers and binaries. Scanning only the image pulled for a laptop's architecture cannot prove another platform is clean. Multi-architecture release pipelines must resolve the **index digest and child manifest digests**, then scan every platform the organization deploys.

## 15. Threat Model: Who Can Extract Secrets, Where, and With What Consequences?

### 15.1. Threat Actors and Access Paths

| Actor | Initial Privileges | Where Exposed Data Can Be Accessed |
|---|---|---|
| Registry pull user | `pull` images from repository | Config, history, and layers of pullable images |
| Developer/contractor with shared artifact | Download tar or inspect image | Local copies, exported archives, metadata |
| Shared CI builder user | Cache/worker access per policy | Intermediate layers, logs, and outputs |
| Attacker compromising CI identity | Build/push permissions and job-injected secrets | Build environment, caches, artifacts, registry |
| Attacker compromising workload | RCE inside container process | Runtime-injected secrets; image-baked files if permissions allow |
| User with backup/mirror access | Access to image/cache replicas | Retained artifacts outside the primary registry |

### 15.2. Key Risks by Secret Type

| Secret Baked Into Image | Potential Attack | Early Actions |
|---|---|---|
| Registry push token | Push malicious images or overwrite authorized artifacts | Revoke token; audit recent pushes/digests |
| Cloud access key | Access buckets/VMs/KMS per IAM | Revoke/rotate; review cloud audit events |
| Database password | Read or alter data if network-reachable | Rotate; inspect network and auth logs |
| TLS private key | Impersonate service or conduct TLS-related attacks under suitable conditions | Replace key/certificate; check trust/revocation |
| High-privilege kubeconfig | Manipulate Kubernetes API per RBAC | Revoke credential; audit API, reduce RBAC |
| Signing key | Sign unauthorized artifacts or tokens | Revoke key/trust, assess published artifacts |
| Expired short-lived token | May no longer hold active rights, but still represents exposure | Verify expired/revoked state; investigate activity during its valid window |

Never judge severity solely from a filename. Evaluate **credential scope, validity, exposure window, audience, artifact read permissions, and signs of misuse**.

### 15.3. Even a "Private" Image Has Multiple Readers

Principals can hold pull access for deployment, CI, vulnerability scanning, backups, mirroring, or debugging. A private registry restricts distribution, **not an assurance that only the application sees image contents**. Therefore, never bake secrets hoping a private registry keeps them safe.

## 16. Read-Only Image Audit Procedure

### 16.1. Identify the Artifact Before Inspecting

A report can begin with:

~~~text
Service: example-service
Repository: registry.example.org/team/example-service
Tag: release-placeholder
Manifest/index digest: sha256:<VERIFIED_DIGEST>
Platform: linux/amd64
CI run ID: <AUTHORIZED_BUILD_ID>
Inspection date: <ISO_8601_DATE>
Owner: <SERVICE_OWNER>
~~~

This is a template with placeholders, not an actual result. Ensure the operator is authorized to pull and inspect the image. **Avoid uploading suspect artifacts to public registries or external tools** just to scan them.

### 16.2. Basic Audit Commands

~~~bash
# Run only on images authorized for inspection; output may be sensitive.
docker image history --no-trunc IMAGE_REF
docker image inspect IMAGE_REF --format '{{json .Config.Env}}'
docker image inspect IMAGE_REF --format '{{json .Config.Labels}}'
docker image inspect IMAGE_REF --format '{{json .RootFS.Layers}}'
~~~

Use controlled environments and logs. For suspect images:

- Do not paste raw `history`/`Env`/`Labels` into open channels.
- If evidence must be recorded, store it in a protected location and redact before sharing.
- Use least privilege to pull/inspect; running the image is not required.
- If manual layer analysis is needed, treat archives as **untrusted data**—do not execute code or extract indiscriminately on production hosts.

### 16.3. Distinguish Image Scans From Container Runtime Scans

`docker run IMAGE_REF ...` lets you inspect the merged rootfs, **not deleted files in earlier layers**. A container running non-root might lack runtime permissions to read a path, yet anyone holding the image blobs can read the layer with archive tools. Retention assessments must therefore inspect the image artifact rather than merely running `ls` inside a container.

### 16.4. Essential Questions to Ask About Your Scanner

1. Does the scanner read a manifest/index or only a local image ID?
2. Does it scan all platform manifests or only the current architecture?
3. Does it inspect historical layers and whiteouts?
4. Does it check `Config.Env`, `Labels`, and `History.CreatedBy`?
5. Does it inspect compressed files/binaries, and what are its size limits?
6. Does it store raw secrets in scanner reports or logs?
7. Is there a procedure to rotate/revoke if a rule discovers a valid token?

## 17. Lab A — Observing Synthetic Data in Image Metadata

**Objective:** demonstrate that `ENV` and `LABEL` values can be read from image config without running a service and without real credentials.

**Prerequisites:** a lab host authorized to use Docker Engine/BuildKit; Alpine image permitted by policy. If only a rootful daemon exists on a shared host, do not escalate with `sudo` to complete the exercise. Never push any lab image.

### 17.1. Prepare an Isolated Directory

~~~bash
META_LAB="$(mktemp -d)"
chmod 700 "$META_LAB"
cat > "$META_LAB/Dockerfile" <<'DOCKERFILE'
FROM alpine:3.20
ENV TRAINING_MARKER=FAKE_META_VALUE_NOT_A_CREDENTIAL
LABEL training.scope="LOCAL_LAB_ONLY"
CMD ["sh", "-c", "echo lab"]
DOCKERFILE
~~~

In this lab, `TRAINING_MARKER` is **synthetic data**; never substitute real tokens, passwords, private keys, or sensitive endpoints.

### 17.2. Build and Inspect

~~~bash
docker build -t local/secret-metadata-demo:lab "$META_LAB"
docker image inspect local/secret-metadata-demo:lab \
  --format '{{json .Config.Env}}'
docker image inspect local/secret-metadata-demo:lab \
  --format '{{json .Config.Labels}}'
docker image history --no-trunc local/secret-metadata-demo:lab
~~~

**Expected observation:** the synthetic `ENV` marker appears in image config; the label also appears. History may show metadata steps formatted per builder behavior. If output differs, record the builder/version and actual output without fabricating results.

### 17.3. Explaining the Result

Anyone authorized to inspect the image can see the marker without running a container. If that value were a real credential, the secret would reside in artifact metadata and must be treated as exposed across the image's distribution scope.

### 17.4. Clean Up the Lab

~~~bash
docker image rm local/secret-metadata-demo:lab
printf 'META_LAB=%s\n' "$META_LAB"
ls -la "$META_LAB"
# Only after confirming META_LAB is the dedicated temporary directory with the mock file:
rm -f -- "$META_LAB/Dockerfile"
rmdir -- "$META_LAB"
~~~

If the variable points elsewhere or is unset, **do not run cleanup commands**. Never run `docker system prune` on a shared host.

## 18. Lab B — File Absent From Rootfs Yet Present in an Earlier Layer

**Objective:** distinguish a missing path from bytes erased across all layers. Use only `FAKE_LAYER_MARKER_NOT_A_CREDENTIAL`, with no real secrets.

### 18.1. Build Two Layers Creating and Deleting a Synthetic File

~~~bash
LAYER_LAB="$(mktemp -d)"
chmod 700 "$LAYER_LAB"
cat > "$LAYER_LAB/Dockerfile" <<'DOCKERFILE'
FROM alpine:3.20
RUN mkdir -p /opt/training \
 && printf 'FAKE_LAYER_MARKER_NOT_A_CREDENTIAL\n' > /opt/training/demo.txt
RUN rm -f /opt/training/demo.txt
CMD ["sh", "-c", "test ! -e /opt/training/demo.txt && echo 'not visible in merged rootfs'"]
DOCKERFILE

docker build -t local/secret-layer-demo:lab "$LAYER_LAB"
docker run --rm --network none --read-only \
  --cap-drop ALL --security-opt no-new-privileges \
  local/secret-layer-demo:lab
~~~

Printing the confirmation line proves only that the file does not appear in the final merged rootfs.

### 18.2. Inspect History

~~~bash
docker image history --no-trunc local/secret-layer-demo:lab
docker image inspect local/secret-layer-demo:lab \
  --format '{{json .RootFS.Layers}}'
~~~

History may display both the creation and deletion commands. The synthetic marker from the Dockerfile may also appear in history. **Never use this method to test real tokens.**

### 18.3. Export the Image to a Lab Archive

~~~bash
docker image save -o "$LAYER_LAB/demo-image.tar" \
  local/secret-layer-demo:lab
tar -tf "$LAYER_LAB/demo-image.tar" | head -n 40
~~~

In some Docker archive layouts, the listing includes `manifest.json` and `.../layer.tar` entries. Layouts vary by engine, version, and export mode. Inspect the actual member names in the tar, then **list** the files inside the relevant layer without extracting blindly:

~~~bash
# Only after identifying the actual member from tar -tf, replace the placeholder.
tar -xOf "$LAYER_LAB/demo-image.tar" MEMBER_LAYER_TAR | tar -tf -
~~~

When analyzing the lab archive, expect one layer containing `opt/training/demo.txt` and another recording the deletion/whiteout. Do not hardcode guessed member names or execute extracted files. For untrusted images, perform analysis inside a dedicated sandbox rather than unpacking onto a production host.

### 18.4. Security Analysis

If this were a real token, `RUN rm` would not be valid remediation. The secret can be recovered from the layer; you must rotate/revoke, remove the build input, rebuild a clean image, and manage old copies.

### 18.5. Clean Up Only Lab Objects

~~~bash
docker image rm local/secret-layer-demo:lab
printf 'LAYER_LAB=%s\n' "$LAYER_LAB"
ls -la "$LAYER_LAB"
# Only after confirming the exact lab directory:
rm -f -- "$LAYER_LAB/Dockerfile" "$LAYER_LAB/demo-image.tar"
rmdir -- "$LAYER_LAB"
~~~

Do not delete unrelated files or run system-wide daemon prune commands.

## 19. Lab C — BuildKit Secret Mounts Instead of ARG/COPY

**Objective:** demonstrate that a secret mount is present only during the authorized build step and does not automatically become a file in the final image. All data used is **completely synthetic**.

### 19.1. Preparation

~~~bash
MOUNT_LAB="$(mktemp -d)"
chmod 700 "$MOUNT_LAB"
printf 'FAKE_TOKEN_FOR_TRAINING_ONLY\n' > "$MOUNT_LAB/mock-token.txt"
chmod 600 "$MOUNT_LAB/mock-token.txt"

# Exclude the mock file from the default build context:
cat > "$MOUNT_LAB/.dockerignore" <<'IGNORE'
mock-token.txt
IGNORE

cat > "$MOUNT_LAB/Dockerfile" <<'DOCKERFILE'
# syntax=docker/dockerfile:1
FROM alpine:3.20
RUN --mount=type=secret,id=training_token,required=true \
    test -s /run/secrets/training_token
CMD ["sh", "-c", "test ! -e /run/secrets/training_token && echo 'secret mount absent at runtime'"]
DOCKERFILE
~~~

### 19.2. Build Using a Secret Mount

~~~bash
docker build \
  --secret id=training_token,src="$MOUNT_LAB/mock-token.txt" \
  -t local/secret-buildkit-demo:lab "$MOUNT_LAB"

docker run --rm --network none --read-only \
  --cap-drop ALL --security-opt no-new-privileges \
  local/secret-buildkit-demo:lab

docker image history --no-trunc local/secret-buildkit-demo:lab
docker image inspect local/secret-buildkit-demo:lab \
  --format '{{json .Config.Env}}'
~~~

**Expected:** the build step verifies the mounted file exists, yet at runtime no file exists at that path; image history may show the **secret mount name/id** without containing the synthetic value, because the build command only ran `test -s` and neither copied nor printed it.

This illustrates normal behavior, not proof that every build using a secret mount is safe. A script receiving the mount that intentionally copies or logs the token can still leak it.

### 19.3. Clean Up the Lab

~~~bash
docker image rm local/secret-buildkit-demo:lab
printf 'MOUNT_LAB=%s\n' "$MOUNT_LAB"
ls -la "$MOUNT_LAB"
# Clean up only after confirming it is the dedicated lab directory:
rm -f -- "$MOUNT_LAB/Dockerfile" "$MOUNT_LAB/.dockerignore"
rm -f -- "$MOUNT_LAB/mock-token.txt"
rmdir -- "$MOUNT_LAB"
~~~

## 20. Lab D — Static Review of Secret Paths Through a Dockerfile

**Objective:** practice reasoning even without a Docker Engine. All values are synthetic markers.

### 20.1. Scenario Dockerfile

~~~dockerfile
# For analysis only; do not use in production.
FROM alpine:3.20 AS build
ARG REGISTRY_PASSWORD
WORKDIR /src
COPY . .
RUN printf 'FAKE_FILE_MARKER\n' > /tmp/demo.txt
RUN rm /tmp/demo.txt
RUN echo "compile-demo"

FROM alpine:3.20 AS final
COPY --from=build /src/out/app /app
ENV APP_MODE=production
USER 10001:10001
CMD ["/app"]
~~~

### 20.2. Classify Each Data Element

| Element | Where Can It Reside? | Assessment |
|---|---|---|
| `ARG REGISTRY_PASSWORD` | Build inputs, invocation/metadata/logs/cache depending on builder | Never use for real passwords |
| `COPY . .` | Builder layer/cache; propagates to final if copied into build output | Requires `.dockerignore` and selective `COPY` |
| `FAKE_FILE_MARKER` | Earlier builder layer and `CreatedBy`/history | Deleting in a later layer does not remove the old blob |
| `/src/out/app` | Final image if the build step produces the file | Must scan output; could have embedded data |
| `APP_MODE=production` | Final config/env | Non-sensitive if it is a public configuration value |
| `USER 10001` | Config/process identity | Reduces runtime privileges; does not remove secrets from the image |

**Exercise:** redesign using a narrow default context, selective `COPY`, BuildKit secret mounts, multi-stage copying only valid outputs, non-root final stage, and CI secret scanning. Explain why the builder cache must still be controlled.

### 20.3. Open Questions

- If `REGISTRY_PASSWORD` is unused in any instruction, can you conclude it is absent from the final image?
- Does a `RUN rm` instruction in the builder clean up an exported remote cache?
- If `COPY --from=build` copies only a binary, could the binary still contain a token?
- If the final image is clean, could CI logs still contain the token?

Hint: examine **how `ARG` is passed and used**, builder mode, outputs/caches, and actual logs. Do not draw absolute conclusions solely from seeing an `ARG` line.

## 21. Building Policy-as-Code to Block Secrets Before Image Push

### 21.1. Minimum Control Chain

~~~mermaid
flowchart TD
  SRC["Git commit + Dockerfile"] --> S1["Repo/Git secret scan"]
  S1 --> S2["Context / .dockerignore / COPY review"]
  S2 --> B["Build with scoped identity + secret mounts"]
  B --> S3["Final filesystem + layers + history/config scan"]
  S3 --> S4["SBOM + provenance + signature verification"]
  S4 --> G{"Policy gate pass?"}
  G -->|"No"| BL["Quarantine, ticket, handle secret"]
  G -->|"Yes"| PR["Push/promote by digest"]
  PR --> AD["K8s/registry admission verify"]
  AD --> RT["Runtime monitoring + secret rotation"]
~~~

A single rule banning `ENV PASSWORD` is helpful but insufficient; tokens can hide in binaries, caches, or unsuspicious filenames. CI gates should combine:

- Source/history secret scanning.
- Dockerfile rules (`ARG`/`ENV`/`LABEL`, `COPY .`, URLs with credentials).
- Context validation, ignore rules, and build target inventory.
- Image content scanning **that explicitly states whether historical layers are checked**.
- Config/history inspection.
- Builder/remote cache access policies.
- Secret manager integration and pipeline identities.
- Digest-based promotion and admission policies.

### 21.2. Illustrative Pseudo-Policy

~~~yaml
# GOVERNANCE MODEL; NOT a schema for a specific CI/Kubernetes tool.
secret_protection_policy:
  input:
    scan_repository_history: true
    validate_dockerignore: true
    review_copy_all: true
    prohibit_literal_credentials: true
  builder:
    use_scoped_short_lived_identity: true
    secrets_via_ephemeral_mounts: true
    deny_secrets_in_build_args_or_env: true
    restrict_network_egress: true
    isolate_cache_by_trust_boundary: true
  artifact:
    inspect_config_and_history: true
    scan_final_filesystem: true
    scan_historical_layers: true
    check_all_published_platforms: true
    verify_provenance_and_signatures: true
  release:
    push_only_approved_digests: true
    restrict_registry_pull_permissions: true
    retain_redacted_scan_evidence: true
  incident:
    revoke_compromised_credentials: true
    quarantine_affected_artifacts: true
    rebuild_from_clean_inputs: true
    investigate_registry_mirrors_and_caches: true
~~~

This snippet is a **conceptual template** to translate into organizational rules. Write tests verifying that policies do not just check file presence, but actively reject a Dockerfile containing a synthetic marker.

### 21.3. Protecting Scan Reports

A scanner that detects a secret can itself become a distribution leak if it logs raw values. Always:

1. Restrict report viewing permissions and retention.
2. Redact values, retaining only the path, rule, type, and safe fingerprint needed for triage.
3. Never post raw findings to Slack, email, or PR comments.
4. Maintain an emergency procedure for findings involving active credentials.
5. Verify the tool does not transmit token samples to unapproved external services.

### 21.4. Never Rely on a "Green Build" as Sole Proof

A CI job might:

- Scan only source code, not the built image.
- Scan a stale tag instead of the newly built digest.
- Scan `amd64` while publishing `arm64` as well.
- Run the scanner in informational mode without enforcing failure.
- Publish the artifact before checks complete.

Policies must bind **exact digest, job/commit, platforms, and gate status** prior to publishing or promoting.

## 22. Responding When a Real Secret Enters an Image

### 22.1. Dual Objective

Execute **two tracks in parallel**:

1. **Neutralize the exposed secret's power** as fast as risk dictates: revoke/rotate/disable.
2. **Eliminate the root cause and controllable copies:** fix the Dockerfile/build, rebuild cleanly, quarantine artifacts, and handle mirrors/caches.

Do not wait until blob deletion finishes before rotating. Do not declare the incident resolved simply because the secret was replaced in a new image while the old artifact remains in use.

### 22.2. Ordered Runbook

| Step | Action Required | Evidence to Preserve |
|---|---|---|
| 1. Validate | Secret type, owner, validity, privilege level | Type, owner, timestamps, redacted fingerprint |
| 2. Scope | Identify digests, layers/config/history, platforms, tags | Manifest/index IDs, finding locations |
| 3. Revoke/rotate | Revoke credential, issue new least-privilege credential | Rotation record, access audit |
| 4. Block distribution | Block push/promote/deploy of affected digests | Registry/admission policy events |
| 5. Assess access | Registry pulls, mirrors, builder caches, CI logs, node caches | Time window and relevant principals |
| 6. Fix root cause | Remove bad `COPY/ARG/ENV`, adopt secret manager/mount | Reviewed commit, pipeline change |
| 7. Clean rebuild | Use trusted base/toolchain, scan layers/history/config | New digest, SBOM, scan, provenance |
| 8. Deploy and verify | Roll out all workloads running affected digests | Pod `imageID`s, service telemetry |
| 9. Controlled cleanup | Retention/deletion/GC on registries/caches/mirrors under admin control | Cleanup tickets and per-system confirmation |
| 10. Post-incident | Root cause, policy gaps, timeline, owner | Runbook, test, and monitoring updates |

### 22.3. Assessing Credential Misuse

Finding a credential inside an image is not itself proof of unauthorized use. Still, it **could** have been accessed by any principal with pull permissions during the exposure window. Investigate:

- Cloud provider and secret manager audit logs.
- Database authentication logs and network access.
- Registry push/pull events.
- Kubernetes API audits related to service accounts or kubeconfigs.
- CI identity usage and deployment events.

If logs lack sufficient retention, document the gap explicitly; never interpret "no logs found" as "no access occurred."

### 22.4. What to Report and What Not to Report

Record:

~~~text
Incident ID: <ticket>
Image index/manifest digest: <verified digest>
Layer/config/history location: <path or rule location>
Credential type: registry token
Credential owner: <team>
Exposure window: <time range>
Revocation status: confirmed / pending
Affected environments: <scope>
Remaining uncontrolled copies: <known or unknown>
~~~

Never include verbatim secrets, raw private keys, full tokenized URLs, or database dumps in general incident reports. If raw forensic evidence must be retained, store it under dedicated custody and strict access controls.

## 23. Kubernetes and Runtime: Inject Secrets at Runtime, Do Not Bake Into Images

### 23.1. Runtime Secret Delivery vs. Build Secrets

An image should be deployable across dev, staging, and production **without carrying static credentials for any environment**. Workloads receive secrets at runtime through appropriate mechanisms:

- Kubernetes Secrets or external secret providers/CSI drivers.
- Cloud workload identity or short-lived credentials.
- Vault/secret manager using workload-identity-based authentication.

Example Pod illustrating **mounting an existing Secret**:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: secret-reader-demo
  namespace: training
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.org/approved/app@sha256:REPLACE_WITH_VERIFIED_DIGEST
      command: ["/app"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: app-credential
          mountPath: /run/credentials
          readOnly: true
  volumes:
    - name: app-credential
      secret:
        secretName: app-credential
        defaultMode: 0400
~~~

**This is a template, not directly applicable:** the image digest is a placeholder, the Secret/namespace/app do not yet exist, and `defaultMode: 0400` may deny read access to UID 10001 if the mounted file belongs to a different owner/group. Verify UID/GID, `fsGroup`/CSI semantics, mode, SELinux/LSM, and permissions on your actual cluster; never relax permissions to world-readable just to make the app run.

### 23.2. Kubernetes Secrets Carry Their Own Risks

- Base64 in YAML `data` **is encoding, not encryption**.
- Encryption of Secrets at rest in etcd must be configured per cluster policy.
- RBAC must restrict `get/list/watch` permissions; avoid granting broad namespace-wide access.
- Secrets can leak via debug tools/logs, PodSpec/env, or application output if misoperated.
- Mounted Secrets remain readable by authorized processes; a container suffering RCE can read them.
- Rotation may require application reload/restart or provider integration; do not assume every update propagates instantaneously.

Principle: deliver secrets **after the image has been built and verified**, using workload identity, least privilege, and an appropriate lifecycle.

### 23.3. Runtime Env Injection Differs From Image ENV

If Kubernetes injects a secret as an environment variable at process startup, the value is not necessarily baked into the original OCI image configuration; however, actors with access to the process, node, logs, or debugging tools can still observe it. Do not use this difference to claim env injection is always safer than file mounts. Evaluate access rights, lifecycle, and rotation support under your threat model.

### 23.4. Runtime Least Privilege Does Not Erase Baked Data

`runAsNonRoot`, user namespaces, seccomp, AppArmor/SELinux, dropped capabilities, and read-only rootfs reduce runtime impact, **yet do not remove tokens from image layers** for anyone authorized to pull the image. Both **image security** and **runtime secret management** are required.

## 24. Monitoring and Operational Metrics for Secret Leakage

### 24.1. Measurable Signals

| Signal | Source | Interpretation |
|---|---|---|
| Count of policies blocking `ARG/ENV` credentials | Dockerfile policy/CI | Reflects prevention, does not replace layer scans |
| Percentage of images with layer-aware secret scans | CI/registry scanning | Artifact detection coverage |
| Image digests lacking valid scans | Registry inventory | Uninspected risk |
| Time to rotate tokens after detection | Secret manager/incident logs | Privilege revocation speed |
| Quarantined digests still running | Registry + cluster `imageID`s | Residual deployment risk |
| Remote cache/CI artifact retention | Builder/CI metadata | Scope of copies requiring governance |
| Registry pull anomalies | Registry audit logs | Unusual access signal; not proof of exfiltration alone |
| Abnormal workload file reads/egress | Runtime/eBPF/network telemetry per policy | Supports investigation of secret misuse |

### 24.2. Do Not Chase "0 Findings" by Disabling Scanners

A dashboard can look artificially green because:

- Scanners check only the merged filesystem.
- Builder images and caches are excluded.
- Other architectures/platforms are unscanned.
- Scanner databases/rules are outdated.
- Findings are suppressed indefinitely.

Metrics must record **coverage scope and evidence freshness**. Never report an image count as "scanned" unless each scan maps to the exact running digest.

### 24.3. Periodic Review Routine

1. Review build targets, ignore rules, and secret delivery paths.
2. Audit permissions of CI and registry identities.
3. Inspect remote caches, artifacts, and retention settings.
4. Re-scan active digests whenever rules/databases update.
5. Verify exceptions carry owners, expiration dates, and valid justifications.
6. Practice revoke/quarantine/rollout drills using synthetic data per the runbook.

## 25. Common Misconceptions

| Misconception | Reality |
|---|---|
| "Deleting a file at the end of the Dockerfile makes the image clean." | Earlier layers can still hold the bytes; whiteouts only hide paths in the final rootfs. |
| "Having `.dockerignore` guarantees secrets cannot leak." | Ignore rules filter only matching contexts, not metadata, `RUN` commands, remote fetches, or stale caches. |
| "`ARG` is temporary, so storing tokens there is fine." | `ARG` is not a secret channel; it can surface in metadata/logs depending on usage. |
| "`ENV` exists only while the container runs." | `ENV` persists in image config and can be read without starting a container. |
| "With multi-stage builds, builder stages can freely hold secrets." | Builder caches, logs, and outputs can retain or expose secrets. |
| "BuildKit secret mounts stop malicious scripts." | Scripts authorized to read the mount can still copy, log, or exfiltrate the secret. |
| "Nothing in `docker history` means it is safe." | Secrets can reside in layers, binaries, caches, or config. |
| "A signed image cannot contain secrets." | Signatures do not verify secret absence. |
| "A clean SBOM means the secret scan passed." | SBOMs serve a different purpose and do not inventory all credentials. |
| "Rootless/non-root users cannot inspect layers." | Anyone with pull rights can analyze downloaded artifacts regardless of runtime privileges. |
| "Our registry is private, so tokens in images are harmless." | Many principals hold pull/mirror/backup access; tokens must be managed independently. |
| "Deleting a tag removes all copies." | Digests, blobs, mirrors, caches, exported tars, and host nodes have separate lifecycles. |
| "An expired token needs no investigation." | Verify validity during the exposure window and assess potential impact. |
| "CI secret masking makes all logs safe." | Encoding, splitting, formatting, or other commands can bypass masking. |
| "Runtime Kubernetes Secrets are encrypted because `data` is Base64." | Base64 is not encryption; encryption at rest, RBAC, and workload controls are needed. |

## 26. Scenarios and Review Questions

### Scenario 1 — COPY Followed by RM

A Dockerfile runs `COPY key.pem /root/key.pem` in an earlier layer and `RUN rm /root/key.pem` in a later layer. The running container lacks the file.

**Answer:** Do not accept this as remediated. The secret can still reside in the earlier layer's blob; determine whether it is real or synthetic, assess exposure, rotate/revoke, and rebuild from clean inputs.

### Scenario 2 — Password in ENV

A service Dockerfile declares `ENV DB_PASSWORD=...` without creating a secret file.

**Answer:** The value can reside in image config and be extracted via `inspect` without running a container. Switch to runtime secret delivery and remediate the old credential if already published.

### Scenario 3 — ARG in CI

CI masks `--build-arg PACKAGE_TOKEN=...` in logs, so the team considers it safe.

**Answer:** Insufficient; `ARG` is not a secret manager. Check how it is used, inspect metadata/history/cache/provenance, and switch to BuildKit secret mounts or an appropriate identity.

### Scenario 4 — Proper Secret Mount, Flawed Script

A build uses `RUN --mount=type=secret`, yet the script executes `cp` to `/out/app/config` for debugging.

**Answer:** Build outputs may contain the secret and be copied into the final image. Fix the script, scan outputs/layers, and rotate if exposed.

### Scenario 5 — Scanning Only the Final Rootfs

The scanner reports no secrets, yet an auditor notices the Dockerfile previously copied and deleted a token file.

**Answer:** Check whether the scanner inspects historical layers/whiteouts; re-scan the relevant blobs and review history/config.

### Scenario 6 — Private Registry

An image containing a token was pushed only to an internal registry. DevOps assumes there is no impact.

**Answer:** Assess all principals with pull access, CI, cluster nodes, mirrors/backups, and revoke the token per risk. Private does not mean unreadable.

### Scenario 7 — Deleting an Affected Tag

After deleting the tag, the team declares the incident closed.

**Answer:** Check whether digests/manifests remain referenced, along with GC, mirrors, caches, hosts, and credential rotation; deleting a tag does not remove all copies.

### Scenario 8 — Stale Layer in Builder Cache

The new image is clean, yet a remote cache remains shared across teams.

**Answer:** Intermediate layers containing the secret may still exist there. Inventory export scope, IAM, and perform targeted cleanup without blindly pruning shared hosts.

### Scenario 9 — Non-Root Kubernetes Pod

A Pod enforces `runAsNonRoot: true`, `readOnlyRootFilesystem: true`, and seccomp, yet an image layer holds a cloud key.

**Answer:** Runtime controls do not remove keys from image artifacts. Fix the build, rotate the key, and handle old images.

### Scenario 10 — Expired Short-Lived Token

An old image contains a token that expired yesterday.

**Answer:** Confirm expiration and review logs across its active window, revoke if not already invalidated, and evaluate whether data was accessed or other privileges were chained.

### Scenario 11 — Multi-Platform Image

The scanner checked only `linux/amd64`, while deployments use `linux/arm64`.

**Answer:** There is no evidence covering `arm64`; inspect the index, child manifests, and scan all published platforms.

### Scenario 12 — Provenance Exposing Build Parameters

A public attestation contains internal URLs and private build parameters.

**Answer:** Review provenance configuration and publication scope, classify the data, restrict read permissions, and avoid passing secrets via build parameters.

### Synthesis Questions

1. Does someone with image pull access need host root privileges to read layers? **Not necessarily**; they can use tools to inspect downloaded artifacts.
2. Can you infer the number of filesystem layers from the number of lines in `docker history`? **No**; metadata steps may not produce diff layers.
3. Does `.dockerignore` clean caches from prior builds? **No**.
4. Can secret mounts replace runtime secret delivery? **No**; they address different phases and trust boundaries.
5. Why record digests rather than only tags during an incident? **Tags are mutable**, whereas a digest identifies the exact analyzed artifact.
6. Why prioritize rotation before GC? **Downloaded copies cannot always be recalled**, whereas revoking authority immediately limits damage.

## 27. DevSecOps Checklist: Preventing Credentials From Entering Images

### Pre-Build

- [ ] Source and Git history are scanned per policy; no tokens/private keys committed.
- [ ] Context root is defined; `.dockerignore` excludes credentials, dumps, caches, and unneeded files.
- [ ] All Dockerfile-specific, named, and remote contexts are reviewed.
- [ ] `COPY` is selective, avoiding unverified `COPY . .`.
- [ ] No hardcoded secrets in `RUN`, URLs, `ARG`, `ENV`, `LABEL`, `CMD`/`HEALTHCHECK`.
- [ ] CI credentials have minimal scope, short duration, and clear owners.

### During Build

- [ ] Secrets are provided via build secret/SSH mounts or approved mechanisms.
- [ ] Secrets are never echoed, copied, or sent to files, binaries, layers, logs, or unintended network destinations.
- [ ] Builders have appropriate identity, access, egress, and cache policies.
- [ ] Package managers do not persist auth config or sensitive verbose logs.
- [ ] Multi-stage builds copy only verified outputs into the final image.
- [ ] Intermediate caches containing unshareable data are not exported broadly.

### Pre-Publish

- [ ] Both the final rootfs **and** historical layers are scanned as needed/supported.
- [ ] Image config/history/labels/entrypoints are reviewed; raw secret outputs are never published.
- [ ] All published platform manifests are verified.
- [ ] SBOM, provenance, and signature verification are bound to the exact output digest.
- [ ] Gates block findings above acceptable risk thresholds.
- [ ] Registry pull/push access has tight IAM and auditing.

### Runtime

- [ ] Images contain no environment-specific credentials for dev, staging, or production.
- [ ] Runtime secrets are injected via workload identity, secret managers, or approved controllers.
- [ ] Kubernetes Secrets have RBAC, encryption policies, and lifecycle management.
- [ ] Pods/containers do not mount unnecessary secrets or sockets.
- [ ] Non-root, minimal capabilities/LSM/seccomp, and read-only rootfs are applied appropriately.
- [ ] Applications do not write secrets into logs, dumps, caches, or unintended volumes.

### Response

- [ ] Every secret has an owner and risk classification.
- [ ] Emergency rotate/revoke procedures exist without waiting for image cleanup.
- [ ] Capability exists to identify affected image digests, tags, platforms, CI runs, and deployments.
- [ ] Policies exist to quarantine digests and run clean build/promotion pipelines.
- [ ] Inventory covers registry mirrors, caches, backups, and developer endpoints.
- [ ] Redacted evidence is preserved and unverified gaps are documented explicitly.
- [ ] Tests use **synthetic markers**, never real credentials as fixtures.

## 28. References

Cross-check official documentation for your deployed Docker, BuildKit, registry, and Kubernetes versions:

1. [OCI Image Specification](https://github.com/opencontainers/image-spec) — manifests, image config, layers, whiteouts, digests, and image indexes.
2. [Docker — Dockerfile reference](https://docs.docker.com/reference/dockerfile/) — `FROM`, `COPY`, `ARG`, `ENV`, `RUN`, and build mounts.
3. [Docker — Build secrets](https://docs.docker.com/build/building/secrets/) — BuildKit secret mounts and SSH mounts.
4. [Docker — Build context](https://docs.docker.com/build/concepts/context/) — `.dockerignore` and builder input sources.
5. [Docker — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/) — separating builder and final images.
6. [Docker — Build cache backends](https://docs.docker.com/build/cache/backends/) — local/remote caches and export scope.
7. [Docker — Image history](https://docs.docker.com/reference/cli/docker/image/history/) — inspecting image history steps.
8. [Docker — Image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/) — image metadata and configuration.
9. [Docker — Build attestations](https://docs.docker.com/build/metadata/attestations/) — SBOM and provenance metadata.
10. [Docker — Build best practices](https://docs.docker.com/build/building/best-practices/) — image design, updates, and data minimization.
11. [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — runtime secret injection and limitations.
12. [Kubernetes — Good practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/) — RBAC, encryption, access permissions, and lifecycle.
13. [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — image references, digests, and pull policies.
14. [OWASP — Docker Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html) — image and runtime controls.
15. [OpenSSF SLSA](https://slsa.dev/) — supply chain provenance and integrity.

## 29. Summary: Avoid Binding Secrets to the Image Lifecycle

Secret leaks through images typically stem from one design mistake: **using a broadly distributable artifact to hold authentication data meant to be provisioned under strict control for short periods**. A file deleted from the merged rootfs does not mean its bytes were deleted from earlier layers; `ENV`, `LABEL`, and history can retain data without any file; and builder caches, CI logs, provenance, and registry mirrors create copies outside the running image.

Five essentials to remember:

1. **Never put real credentials in Dockerfiles, image metadata, or filesystem layers.** Use `.dockerignore`, selective `COPY`, and secret scanning from source onward.
2. **Use scoped secret mounts/identities for builds.** Never use `ARG`/`ENV` as a secret channel; build scripts must not copy, log, or exfiltrate mounted data.
3. **Scan the right surfaces.** Inspect config/history, final filesystem, historical layers, caches, and platforms per risk; SBOM/CVE scans do not replace secret scanning.
4. **Deliver runtime secrets via workload identity.** Kubernetes Secrets, secret managers, and CSI must enforce RBAC, permissions, rotation, and monitoring rather than baking environment credentials into images.
5. **If exposed, revoke authority first, then handle copies.** Rotate/revoke, quarantine digests, rebuild cleanly, roll out replacements, and inventory registries, mirrors, caches, and backups without claiming every external copy was erased.

In **DEVSECOPS_CONTAINER_SECURITY**, an image meets secrets management requirements only when the team can explain **where each secret comes from, which exact step receives it, which artifacts never retain it, who can read those artifacts, and how authority is revoked if a control fails**.
