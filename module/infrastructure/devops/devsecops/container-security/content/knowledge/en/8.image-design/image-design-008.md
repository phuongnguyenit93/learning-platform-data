# Layers, Image History, and Retained Data

## 1. From One Deleted File to a Data Leak Incident

When working with containers, many development teams treat an image like an ordinary folder: add a file, delete the file, and assume it is gone. Yet OCI/Docker images are typically **collections of immutable filesystem layers plus metadata**. A deletion in a newer layer hides the file from the **final merged filesystem view**, while the file's bytes can still persist inside an earlier layer, build cache, pushed image, or registry replica.

A Dockerfile might contain a sequence like:

~~~dockerfile
# UNSAFE example when used with sensitive files.
FROM alpine:3.20
COPY credentials.txt /app/credentials.txt
RUN some-command-that-uses-credentials
RUN rm /app/credentials.txt
~~~

In containers launched from the final image, `/app/credentials.txt` will not appear. That **does not prove** the data was purged from the image. The layer created by `COPY` still holds the full file contents. `RUN rm` in the subsequent layer merely records that the path is no longer visible in the merged filesystem.

Within the **Image Design** chapter of **DEVSECOPS_CONTAINER_SECURITY**, this lesson analyzes every place data and build traces can persist: **OCI layers, image configuration/history, build contexts, build caches, registries, CI logs, attestations, image exports, and runtime volumes**. The goal links directly to secrets management, SBOMs, vulnerability scanning, registry protection, Linux privileges, Kubernetes image policies, and incident response across the build–distribute–run lifecycle.

**Unforgettable rule:** *never place real secrets into images, build contexts, or history hoping a later delete or squash will erase all traces*. Prevention upfront is far more reliable than cleanup after artifact release.

### Learning Objectives

After this lesson, you can:

1. Explain OCI image structure: manifest/index, config, layers, and the runtime writable layer.
2. Distinguish the **final filesystem** from **data retained in layer blobs**, **image history**, and **build caches**.
3. Analyze the effects of `FROM`, `RUN`, `COPY`, `ADD`, `ARG`, `ENV`, and metadata instructions.
4. Read `docker image history`, `docker image inspect`, and manifests/digests to uncover retention risks.
5. Explain why deleting files in later layers, renaming tags, or rebuilding on the same base does not guarantee purging secrets.
6. Apply `.dockerignore`, multi-stage builds, and BuildKit secret mounts within each mechanism's exact security limits.
7. Design CI checks for layers/history/caches/registries without leaking secrets into logs.
8. Practice on dummy data, triage risks, and build a revocation runbook when an image leaks secrets.

## 2. Mental Model: Images Are OCI Objects, Not Single Folders

### 2.1. Manifest, Config, and Layers

An OCI image typically consists of:

- **Image manifest:** points to an image configuration and an ordered list of layer descriptors with digest/media type/size.
- **Image configuration:** specifies architecture, OS, entrypoint/cmd, environment variables, user, working directory, labels, filesystem diff IDs, and history entries.
- **Layer blobs:** filesystem deltas packaged per image store/runtime specs; distributed layers are usually compressed tar archives matching their declared media type.
- **Image index (if present):** points to multiple platform manifests, such as `linux/amd64` and `linux/arm64`.

~~~mermaid
flowchart TD
    TAG["Registry tag: service:release"] --> IDX["OCI index (optional)"]
    IDX --> MA["Manifest amd64"]
    IDX --> MB["Manifest arm64"]
    MA --> CFG["Image config / history"]
    MA --> L1["Layer 1: filesystem diff"]
    MA --> L2["Layer 2: filesystem diff"]
    MA --> L3["Layer 3: filesystem diff"]
    L1 --> FS["Merged root filesystem"]
    L2 --> FS
    L3 --> FS
    FS --> WR["Runtime container writable layer"]
~~~

This diagram illustrates the logic of **one manifest**. In OCI, an image index may be omitted if a reference points straight to a manifest; descriptors and blob reuse vary by platform.

**Three digests to distinguish:**

| Identifier | What It References | Limit of Naive Interpretation |
|---|---|---|
| Manifest/index digest | Manifest or image index distributed by registry | If an index, still need per-architecture manifest selection |
| Layer blob digest in manifest | Distributed blob bytes, usually compressed filesystem layer | Does not equal digest of uncompressed contents |
| `rootfs.diff_ids` in image config | Digest of **uncompressed** layer content | Never compare raw strings against blob digests and assume tampering |

Docker's reported **Image ID** typically maps to the image config digest, whereas **repo digests** identify registry artifacts. These fields need not match. For supply-chain control, record **exact digest type, registry, platform, and verified object**.

### 2.2. Filesystem Layers and History Do Not Map Strictly 1:1

Not every Dockerfile line creates a filesystem data layer:

| Dockerfile Instruction | Possible Impact | Security Note |
|---|---|---|
| `FROM` | Selects base image/layers and stage boundary | Inherits base data and history per image mechanics |
| `RUN` | Typically creates a filesystem diff when files change | Command string and build logs can leak data |
| `COPY` | Adds files from build context or another stage | Files added to a layer persist even if deleted later |
| `ADD` | Adds files, handles certain remote/archive forms | Must control sources, data, and reproducibility |
| `ENV` | Image environment configuration metadata | Values are readable from image config and live containers |
| `ARG` | Build-time input | Not a secret vault; values can surface in metadata/history/cache/attestations |
| `LABEL` | Metadata stored in image config | Never store tokens, passwords, or sensitive contents |
| `USER`, `WORKDIR`, `CMD`, `ENTRYPOINT` | Process metadata and runtime behavior | Typically do not create filesystem layers for metadata changes alone |
| `EXPOSE`, `VOLUME` | Metadata | Does not guarantee network rules, mounts, or policies are enforced |

`docker history` or `history` in OCI config can list steps that created no filesystem layer, marked with `empty_layer`. BuildKit and other builders can also optimize and format entries differently. Therefore **never equate history line count with layer blob count**, nor assume history displays every byte in the image.

### 2.3. The Final Filesystem Is a Union Merge

The container runtime presents layers as a unified root filesystem. Newer layers can add, overwrite, or "delete" paths from the top-level view. Final visibility **does not reveal everything sitting in underlying layers**.

Other copies of data may reside in:

- Older pulled image data on hosts.
- Build caches, cache mounts, or remote caches.
- Registry blobs and mirror replicas.
- Downloaded or backed-up image tar/exports.
- CI workspaces, logs, artifact stores, and developer laptops.
- Older image digests still used or referenced by deployments.

A leak cannot be ruled out by running `ls` inside the final container.

## 3. Layers Are Content-Immutable and Deleting Later Is Not Enough

### 3.1. Three-Step Create-and-Delete Example

~~~text
Layer A:
  /opt/app/config.txt

Layer B:
  + /opt/app/demo-marker.txt  (contains LAB_ONLY)

Layer C:
  - /opt/app/demo-marker.txt  (marked deleted in merged filesystem)

Final rootfs:
  /opt/app/config.txt
  /opt/app/demo-marker.txt is invisible

Yet Layer B's blob:
  still retains bytes of demo-marker.txt
~~~

In OCI/Docker tar-based layer filesystems, **whiteout** entries represent deletions or masking of files from lower layers. Placing a whiteout file in a newer layer never rewrites the earlier layer's blob.

Logical illustration:

~~~text
Layer B tar: opt/app/demo-marker.txt
Layer C tar: opt/app/.wh.demo-marker.txt
~~~

This whiteout syntax illustrates the OCI filesystem layer format; internal image store/runtime representations can vary. The key takeaway is: **the path is hidden in the final view; original content is not removed from layer history**.

### 3.2. Deleting in the Same `RUN` vs. the Next `RUN`

Compare:

~~~dockerfile
# PATTERN A: file bytes can persist in the prior layer.
FROM alpine:3.20
RUN printf 'LAB_ONLY_DEMO' > /tmp/demo.txt
RUN rm /tmp/demo.txt
~~~

against:

~~~dockerfile
# PATTERN B: temp file created and removed inside the same RUN.
FROM alpine:3.20
RUN printf 'LAB_ONLY_DEMO' > /tmp/demo.txt && rm /tmp/demo.txt
~~~

In Pattern B, provided the build step stores no related data elsewhere and that step's final layer diff omits the path, the temp file **need not enter the exported filesystem layer**. However:

- The literal `LAB_ONLY_DEMO` sits directly in the Dockerfile and build command, visible via history, source, and CI logs.
- Files, variables, or data may spill into caches, logs, temp directories, or other artifacts.
- Toolchains/build daemons/CI workspaces may leave traces outside the image.
- Real secrets **must never appear in `RUN` command literals**, even if deleted in the same command.

**Never use "create-and-delete in one `RUN`" as a secret-protection method.** Use dedicated secret delivery mechanisms and verify outputs and build caches.

### 3.3. Overwriting or Replacing a File

It is not only `rm`: if a newer layer **overwrites a sensitive file with a clean version**, old bytes in the earlier layer persist. Example:

~~~dockerfile
FROM alpine:3.20
COPY internal-config-with-token.yaml /etc/app/config.yaml
COPY clean-config.yaml /etc/app/config.yaml
~~~

The final filesystem sees `clean-config.yaml`; the first `COPY` layer can still carry the secret. Renaming or overwriting in a later layer does not erase access to the earlier version.

### 3.4. Why Doesn't "Squashing" Solve the Whole Incident?

Some tools can squash/flatten layers into a new artifact. Done and verified properly, that **can** keep a deleted file out of the new image's filesystem. However:

1. Secrets in Git history, CI logs, build contexts, or caches still remain.
2. Old layer blobs may remain in registries, mirrors, and hosts that already pulled the image.
3. New image config/history or provenance might still retain data.
4. Squashing neither revokes credentials nor erases external copies.

Squashing never replaces **blocking secrets from builds**, **rotating credentials**, **clean rebuilds**, and **revoking exposed artifacts**.

## 4. Image History: Inspecting How an Image Was Built

### 4.1. What Does `docker image history` Show?

Common read command:

~~~bash
docker image history --no-trunc IMAGE_REF
~~~

`IMAGE_REF` is an authorized image by tag or digest. Output usually shows image/layer IDs, creation timestamps, `CreatedBy` commands, sizes, and comments. Depending on builder and format, `CreatedBy` reflects build steps or related commands.

**Warning:** history can expose internal paths, URLs, flags, or outright secrets if the Dockerfile/pipeline mishandled inputs. Never paste raw `--no-trunc` output into public tickets, chat channels, or unrestricted logs. Redact before sharing.

### 4.2. Reading Metadata with Inspect

~~~bash
# Read-only commands; run only against authorized environment images.
docker image inspect IMAGE_REF --format '{{json .Config.Env}}'
docker image inspect IMAGE_REF --format '{{json .Config.Labels}}'
docker image inspect IMAGE_REF --format '{{json .Config.User}}'
docker image inspect IMAGE_REF --format '{{json .RootFS.Layers}}'
~~~

Fields are not always populated. More importantly, `.Config.Env` can contain misconfigured sensitive values; run/store outputs strictly under proper access controls, preferring automated rule checks that report locations rather than secret values.

### 4.3. OCI `config.history` and `empty_layer`

Abbreviated **structural illustration**, not output from a specific image:

~~~json
{
  "history": [
    {
      "created_by": "RUN apk add --no-cache ca-certificates"
    },
    {
      "created_by": "ENV APP_MODE=production",
      "empty_layer": true
    },
    {
      "created_by": "COPY app /app"
    }
  ]
}
~~~

A history entry with `empty_layer: true` normally corresponds to a step adding no filesystem diff. Yet never infer that a history entry **without** `empty_layer` must contain a sensitive file. History and filesystems must be inspected **together**.

### 4.4. History Is Not the Only Source

Images can be built by tools that omit readable history, optimize steps, or strip metadata. A "clean" `docker history` **does not prove** layer blobs are secret-free.

Conversely, history may show secret-looking strings that are **dummy values, variable names, or placeholders**. Verify actual values, blast radius, and evidence before declaring an incident.

## 5. Classifying Where Retained Data Can Live

| Location | What Can Be Stored? | Who Can Access It? | Risk Mitigation |
|---|---|---|---|
| Dockerfile/Git | Literal tokens, internal endpoints, paths, comments | Repo users; Git history clones | Never commit secrets; secret scanning and revocation on leak |
| Build context | `.env`, keys, configs, unfiltered source | Builder/remote builders; enters layers if `COPY`ed | `.dockerignore`, minimal context, control remote builders |
| Image filesystem layers | Files added via `COPY`/`ADD`/`RUN`, including later-deleted files | Anyone able to pull/export image or read blobs | Never place secrets in layers; layer-aware scanning |
| Image config/history | `ENV`, labels, command lines, history | Anyone inspecting/pulling image | Keep secrets out of metadata/build args |
| BuildKit/local build cache | Intermediate layers, cache mounts, metadata | Users/daemons with cache access | Isolate builders, scope caches, TTL and policy cleanup |
| Remote registry cache | Intermediate build step blobs | Principals with cache namespace/registry access | Restrict cache export/import access; audit cache modes |
| CI logs and artifacts | Echoed secrets, command output, test artifacts | Pipeline viewers or artifact downloaders | Redaction, masking, log retention, secret-safe scripts |
| Provenance/SBOM/attestations | Build inputs, metadata, package inventory, builder info | Principals with attestation read rights | Audit publication settings and evidence contents |
| Registries/mirrors/backups | Old image manifests and blobs | Pullers, operators, mirror owners | IAM, retention, deletion/GC, replication inventories |
| Running container writable layer | Runtime file writes after container launch | Principals with runtime/container store access | Read-only rootfs, monitoring, clear lifecycle |
| Named volumes/host binds/PVCs | Runtime app data and mounted secrets | Processes per UID/GID/ACL/LSM + storage admins | Volume ownership, encryption, secrets policy, backups |

**Never equate the container's runtime writable layer with OCI image layers.** Runtime writes normally do not mutate the built image manifest. If anything exports/commits container state into a new image, audit that workflow separately.

## 6. Anti-Patterns That Leave Secrets Inside Images

### 6.1. `COPY` Secret Then Delete

~~~dockerfile
# UNSAFE: file can persist in the COPY layer.
FROM alpine:3.20
COPY private-token.txt /tmp/private-token.txt
RUN some-build-step
RUN rm -f /tmp/private-token.txt
~~~

Even if the final container hides the file, the earlier layer keeps its contents. Never use this pattern with real credentials.

### 6.2. Embedding Tokens in `ARG` or `ENV`

~~~dockerfile
# UNSAFE: never pass real secrets like this.
FROM alpine:3.20
ARG API_TOKEN
ENV APP_TOKEN=not-a-real-token
RUN echo "building app"
~~~

`ENV` persists values in the image configuration and travels into container runtime. `ARG` is build-time per Dockerfile semantics, yet **is not a secret-protection mechanism**: values or usage can surface in history, metadata, caches, provenance, or build commands depending on builder and pipeline.

**Do not treat unsetting `ENV` in a later stage as revoking data that already touched an image stage, layer, or log.**

### 6.3. Embedding Passwords in URLs or Command Lines

~~~dockerfile
# UNSAFE: credentials in URLs/commands commonly leave traces.
FROM alpine:3.20
RUN curl https://user:NOT_REAL_PASSWORD@example.invalid/private.tar.gz -o /tmp/pkg
~~~

Tokens can appear in Dockerfiles, history, build logs, build-environment process arguments, or request logs. For private dependencies, use narrowly scoped credentials via managed secret/SSH mounts, never hardcoded in command literals or URLs.

### 6.4. `COPY`ing Entire Directories Including `.git` or `.env`

~~~dockerfile
# RISKY if build context holds sensitive files:
FROM alpine:3.20
WORKDIR /app
COPY . .
~~~

`COPY . .` copies more than active app files. Missing `.dockerignore` rules let `.git`, `.env`, keys, backups, or editor temp files enter the context. Once in a layer, a subsequent `RUN rm` is not enough.

### 6.5. Installing Private Packages and Leaving Credentials in Caches

A package manager can write:

- Config files containing tokens.
- Auth headers/URLs into error logs.
- Cache indexes, git URLs, or build artifacts.
- Lockfiles storing internal URLs.

Even with BuildKit secret mounts, if a tool intentionally **writes secret contents to the filesystem or prints to stdout**, the secret leaks. Verify actual behavior of npm, pip, Maven, Git, curl, or your build tools.

### 6.6. Secrets in Builder Stages Still Carry Risk

Multi-stage builds copy only needed artifacts into the final stage. Yet builder stages may sit in caches, export into remote caches, or be accessed by accounts holding builder privileges. If the builder embeds secrets into **binaries, metadata, or package outputs**, the final stage still carries them.

Multi-stage **reduces unnecessary data**, not acting as a safe vault for tokens.

### 6.7. Data Already Present in Base Images

An upstream image may accidentally ship sensitive files or unwanted history. Running `FROM approved/base:tag` inherits its filesystem layers. If the base already leaked data, a clean downstream Dockerfile **does not guarantee a clean final image**.

Trusted sources, digest pinning, provenance checks, and base/final image scanning remain necessary layers.

## 7. `.dockerignore` Is the First Line of Defense, Not the Only One

### 7.1. Shrinking Build Contexts and Preventing Accidental `COPY`

For local build contexts, Docker filters files using `.dockerignore` before sending the context to the builder. Illustrative sample:

~~~dockerignore
.git
.env
.env.*
**/.env
*.pem
**/*.pem
**/.npmrc
**/id_rsa
secret/
backups/
node_modules/
dist/
~~~

**Verify rules against your exact Docker/BuildKit version and repo layout.** Pattern syntax, negations, and Dockerfile-specific ignore files have nuances. For instance, if an app legitimately needs a public `.pem` certificate, overly broad globs break the build; move public assets to explicit allowed names/folders and document exceptions.

### 7.2. `.dockerignore` Does Not Replace Permissions

Ignore rules reduce accidental files from build contexts, yet:

1. Do not remove secrets already committed to Git history.
2. Do not block secrets created via `RUN` or downloaded over the network.
3. Do not scrub base images or caches from earlier builds.
4. Do not prevent leaks via CLI args, `ENV`, logs, or attestations.
5. Do not protect Docker sockets or remote builders.

**Also audit additional build contexts** (named contexts, remote Git contexts, or cross-stage sources). Every context requires its own data rules and source trust.

### 7.3. Keep Dockerfiles Transparent

Avoid opaque chains of commands or fetching and executing scripts from unverified URLs. Whenever builds touch networks or private repos, document:

- Download sources and artifact verification mechanisms.
- What permissions the build job identity holds.
- Through which channel secrets arrive and which steps see them.
- Which output files are permitted into the final image.
- Which caches get exported and who can access them.

## 8. BuildKit Secret Mounts: Supplying Build Secrets Without Creating Layers

### 8.1. Concept

BuildKit supports secret mounts via Dockerfile syntax:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20
RUN --mount=type=secret,id=build_token,required=true \
    test -s /run/secrets/build_token
CMD ["sh"]
~~~

This example **checks existence only**, never echoing or copying the secret. Under supported BuildKit setups, the secret mounts solely for that `RUN` step and **is not persisted into image filesystem layers** merely from being mounted.

On a lab machine, supply syntax:

~~~bash
docker build \
  --secret id=build_token,src=/path/to/lab-placeholder.txt \
  -t local/buildkit-secret-demo:lab .
~~~

The path must point to a **dedicated placeholder file** with dummy data; never use production tokens in labs. Verify BuildKit syntax and support in your builder environment.

### 8.2. Guarantees Secret Mounts Do Not Provide

Secret mounts **cannot stop** commands inside `RUN` from intentionally:

- Copying the secret to `/app/config` or build outputs.
- Printing contents to build logs.
- Exfiltrating contents over the network to untrusted endpoints.
- Writing tokens into package manager caches.
- Embedding secrets into binaries, metadata, or history via other commands.

Therefore combine **build script reviews, network/registry restrictions, short secret lifetimes, log redaction, cache audits, and image scans**. Never grant secrets wider than the exact job and step needing them.

### 8.3. SSH Mounts for Git Dependencies

When builds must clone private Git repos, BuildKit offers SSH mounts where supported. This beats copying private keys into images, yet:

- SSH keys/agents must remain least-privilege and managed.
- Verify host keys/`known_hosts` to avoid trusting spoofed servers.
- Never write private key material into images or logs.
- Never expose SSH mounts to steps not accessing Git.

**SSH mounts and secret mounts are bounded credential transport tools**, not proof that remote source code or dependencies are safe.

## 9. Multi-Stage Builds: Putting Only Needed Artifacts into Final Images

### 9.1. Architectural Goal

~~~mermaid
flowchart LR
    B["Builder stage: source + toolchain"] --> O["/out/app (verified artifact)"]
    S["Temporary build secret mount"] -.-> B
    O --> F["Final runtime image"]
    F --> C["Container running non-root"]
    CB["Scoped builder cache"] -.-> B
    V["Scan final image + history"] -.-> F
~~~

Structural example with **non-runnable placeholders**:

~~~dockerfile
# syntax=docker/dockerfile:1
# TEMPLATE: replace base digests and paths with verified real values.
FROM example.registry/approved/go-builder:release@sha256:<BUILDER_DIGEST> AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -o /out/app ./cmd/app

FROM example.registry/approved/minimal-runtime:release@sha256:<RUNTIME_DIGEST> AS final
COPY --from=build /out/app /app
USER 10001:10001
ENTRYPOINT ["/app"]
~~~

This is an **architectural template**: digests and repo names are fictitious and cannot build until replaced. The runtime image must supply all libraries/CAs/data used by the app. `CGO_ENABLED=0` alone does not guarantee all filesystem-dependent features work.

### 9.2. How Multi-Stage Reduces Risk

- Keeps toolchains and source trees out of the final image.
- Omits cache folders, test fixtures, and build credentials when unneeded.
- Simplifies verifying final images under non-root/read-only rootfs policies.
- Separates builder image policies from runtime image policies.
- Generates SBOMs and scans dedicated to the final artifact.

**Limitations:** builder stages/caches can still linger outside the final image per build retention policies, and `/out/app` itself can hold secrets if build commands embedded them. Audit outputs and cache storage.

### 9.3. Files "Deleted" from Build Stages Are Not Secret Management

If a secret was `COPY`ed into a builder stage and deleted, the final image may omit that layer because it does not inherit the builder filesystem directly; however, intermediate caches, remote caches, logs, and source still held it. The sound rule stays **never `COPY` secrets**—use secret mounts or short-lived approved identities only.

## 10. Build Caches: Where Data Can Still Linger After Build Completion

### 10.1. Local and Remote Caches

Build caches speed up builds by saving intermediate layers/results when inputs match. Depending on BuildKit/buildx configuration, caches can be:

- Retained locally on the builder.
- Exported to a registry or external storage.
- Shared across build jobs, teams, or repositories.
- Reused by pipelines with matching access.

**Treat remote caches as artifacts potentially holding sensitive data**, especially export modes preserving intermediate layers. Never let untrusted jobs read every cache namespace or poison caches imported by trusted release pipelines.

### 10.2. Secret Mounts vs. Cache Mounts

| BuildKit Mechanism | Purpose | Risks to Distinguish |
|---|---|---|
| `type=secret` | Supplies secret data for one build step | Mount itself does not persist as a layer, yet commands can leak it |
| `type=ssh` | Provides SSH agent/connection access for a step | Build scripts may touch untrusted remotes; verify hosts |
| `type=cache` | Persists and reuses data to accelerate builds | Caches can retain package metadata, binaries, and occasionally secrets |
| Exported layer cache | Reuses intermediate filesystem layers | Can distribute layers holding secrets from earlier flawed builds |

Never treat cache mounts as safe places to store tokens. Cached data outlives builds and can be reused across authorized jobs.

### 10.3. Cleanup Does Not Equal Revocation

Commands like `docker builder prune` clear caches within builder scope, yet:

- Can disrupt concurrent pipelines on shared builders.
- Do not delete remote registry copies, backups, or developer machines.
- Do not revoke already-exposed tokens.
- Do not guarantee layers published to registries are gone.

Perform cleanups strictly per builder-owner runbooks after scoping target objects. **Never run broad prune commands as default lab steps or premature incident reactions.**

## 11. Registries and Image Digests: Deleting a Tag Does Not Delete All Copies

### 11.1. Registries Hold Shared Object References

Tags point to manifests/indexes; manifests reference layer blobs. Multiple images can share layers. Registries may hold multiple tags, digests, and mirror replications.

~~~mermaid
flowchart TB
    T1["Tag release-A"] --> M1["Manifest digest A"]
    T2["Tag rollback-A"] --> M1
    T3["Tag release-B"] --> M2["Manifest digest B"]
    M1 --> L["Shared layer blob"]
    M2 --> L
    M1 --> OLD["Layer containing leaked data"]
    MR["Mirror / cache / backup"] -.-> M1
~~~

**Deleting `release-A` does not necessarily remove manifest A or layer OLD** because other tags/digests, other images, mirrors, retention policies, or pending garbage collection may preserve references.

### 11.2. Revoking a Published Artifact

Upon discovering a secret inside an image:

1. Halt promotions and block the affected digest in deployment/admission policies.
2. Identify **all related tags, manifests, architectures, layers, and replicas**.
3. Build a new image from a clean build context with rotated credentials.
4. Revoke/rotate the secret immediately without waiting for blob deletion.
5. Per registry capabilities, delete manifests/digests and run garbage collection/retention cleanup where supported.
6. Notify owners of mirrors, pull-through caches, backups, and builder caches.
7. Verify clusters actually switched digests across all workloads, including Jobs, CronJobs, and sidecars.
8. Document exposure scope and any copies **not yet confirmed deleted**.

Artifact deletion, retention, immutable tags, and garbage collection **vary by registry and configuration**. Never promise that deleting a tag or running GC purged every copy ever pulled.

### 11.3. Pull Permission Equals Read Access to All Pullable Image Contents

If an account can pull an image, never assume it sees only the merged runtime filesystem. With standard tools and registry access, pullers can download and unpack every manifest and layer blob.

**Image pull permissions are data access policies**: enforce IAM, namespace isolation, network egress, and allowlists. Never place private data inside images expecting "containers won't show it" to protect it.

## 12. Scanning Retained Data: Which Layer Do Scanners Inspect?

### 12.1. Different Types of Checks

| Check Type | What It Looks For | Common Blind Spots |
|---|---|---|
| Repository secret scan | Credentials/keys in source and Git history | Build-time downloads or secrets inside base images |
| Dockerfile/IaC lint | `COPY .`, sensitive `ARG`/`ENV`, root user, build policies | Misses actual layer bytes |
| Image filesystem secret scan | Secret patterns in image files | May scan only merged rootfs, missing deleted files in lower layers |
| Layer-aware secret scan | Contents of individual layer blobs, including lower layers | Metadata/history/logs/caches still need separate checks |
| History/config inspection | `CreatedBy`, `Env`, labels, args | Misses secrets stored inside layer files |
| CVE/vulnerability scan | OS/language packages with advisories | Not specialized for secret detection |
| SBOM generation | Package and component inventory | Does not confirm all secrets were detected |
| Registry/CI artifact audit | Replicas, permissions, retention, provenance | Cannot confirm absence of external exports |

**Never assume an arbitrary image scanner inspects whiteout-deleted files or full history.** Verify exact scanner modes and object scopes; supplement with layer-aware checks where policy requires.

### 12.2. False Positives and False Negatives

Strings like `API_KEY=EXAMPLE_NOT_SECRET` in labs resemble credentials yet hold no real value. Conversely, unconventional token formats can slip past regex rules.

Triage design:

- Verify data type: real credential or placeholder?
- Never paste suspected raw values into tickets.
- Trace origin and exposure surface.
- Confirm credentials are rotated/revoked whenever genuine exposure is possible.
- Record finding, artifact digest, rule version, and review outcome.

When a token might be real, treat it as exposed until disproven; never ask developers to paste the plaintext token into chat to "verify."

## 13. Practice A — Deleting a File in a Later Layer Leaves Traces in an Earlier Layer

**Objective:** observe the difference between the final merged rootfs and layer history. This lab uses the **dummy string `LAB_LAYER_ONLY_NOT_A_SECRET`**; never test with real passwords, SSH keys, or tokens.

**Prerequisites:** authorized Linux/lab machine with Docker Engine or compatible container engine; sufficient disk space, `alpine:3.20` permitted per pull policy. Never use shared production registries or push lab images.

### 13.1. Create a Dockerfile in Your Temporary Lab Directory

These commands are **learner lab instructions**, not requests to create files alongside Knowledge docs:

~~~bash
LAB_DIR="$(mktemp -d)"
chmod 700 "$LAB_DIR"

cat > "$LAB_DIR/Dockerfile" <<'DOCKERFILE'
FROM alpine:3.20
RUN mkdir -p /opt/lab && printf 'LAB_LAYER_ONLY_NOT_A_SECRET\n' > /opt/lab/demo-marker.txt
RUN rm /opt/lab/demo-marker.txt
CMD ["sh", "-c", "test ! -e /opt/lab/demo-marker.txt && echo 'not visible in final rootfs'"]
DOCKERFILE
~~~

### 13.2. Build and Inspect the Final View

~~~bash
docker build -t local/layer-retention-demo:lab "$LAB_DIR"
docker run --rm --network none --read-only \
  --cap-drop ALL --security-opt no-new-privileges \
  local/layer-retention-demo:lab
~~~

If build/run succeed, the command confirms `demo-marker.txt` **is absent from the final rootfs**. That shows only the runtime view, not that bytes vanished from layer blobs.

### 13.3. Read Image History

~~~bash
docker image history --no-trunc local/layer-retention-demo:lab
docker image inspect local/layer-retention-demo:lab \
  --format '{{json .RootFS.Layers}}'
~~~

Locate the file-creation and deletion steps. Because this lab uses a dummy string, reading history leaks no secrets. For real images, avoid sharing raw output because history can contain credentials.

### 13.4. Export the Image Locally in the Lab and Inspect the Archive

~~~bash
docker image save -o "$LAB_DIR/layer-demo.tar" \
  local/layer-retention-demo:lab
tar -tf "$LAB_DIR/layer-demo.tar" | head -n 30
~~~

On Docker Engines using traditional archive layout, listings typically show `manifest.json` and per-layer tar files. Archive layout can vary across tool versions and exporters; **never write production scripts assuming an unverified archive layout**.

If the archive lists members named `.../layer.tar`, learners can:

1. Pick the relevant layer tar from the listing.
2. List files inside that layer from the **lab archive** using `tar`.
3. Observe one layer holding `opt/lab/demo-marker.txt` and the subsequent layer holding the whiteout/marker entry.

Syntax example **only after verifying exact member names from `tar -tf`**:

~~~bash
# Replace MEMBER_LAYER_TAR with an actual member name from the lab archive:
tar -xOf "$LAB_DIR/layer-demo.tar" MEMBER_LAYER_TAR | tar -tf -
~~~

Never run manual archive extraction on untrusted images on production hosts: malicious tars can exploit path traversal or dangerous contents if unpacked blindly. Analyze suspect images only in approved sandboxes treating archives strictly as inert data.

### 13.5. Lab Conclusion and Cleanup

**Expected conclusion:** the file is deleted in the final rootfs, yet data from the layer that added it persists in the image archive. History reveals both operations.

~~~bash
# Remove only the lab image you created.
docker image rm local/layer-retention-demo:lab

# Only after verifying LAB_DIR points to your exact temporary lab folder
# and holds no other data:
printf 'Lab directory: %s\n' "$LAB_DIR"
ls -la "$LAB_DIR"
rm -f -- "$LAB_DIR/Dockerfile" "$LAB_DIR/layer-demo.tar"
rmdir -- "$LAB_DIR"
~~~

Never run cleanup commands if `LAB_DIR` is unset or wrong. Never run `docker image prune -a` or `docker system prune` across shared lab hosts.

## 14. Practice B — BuildKit Secret Mounts with Dummy Data

**Objective:** contrast ephemeral secret mounts with `COPY`/`ENV` baking data into artifacts. Never use real secrets.

### 14.1. Preparation

~~~bash
SECRET_LAB="$(mktemp -d)"
chmod 700 "$SECRET_LAB"
printf 'LAB_FAKE_TOKEN_DO_NOT_USE\n' > "$SECRET_LAB/fake-token.txt"
chmod 600 "$SECRET_LAB/fake-token.txt"

cat > "$SECRET_LAB/Dockerfile" <<'DOCKERFILE'
# syntax=docker/dockerfile:1
FROM alpine:3.20
RUN --mount=type=secret,id=build_token,required=true \
    test -s /run/secrets/build_token
CMD ["sh", "-c", "test ! -e /run/secrets/build_token && echo 'secret mount is not in final image'"]
DOCKERFILE
~~~

### 14.2. Build with Secret Mount

~~~bash
docker build \
  --secret id=build_token,src="$SECRET_LAB/fake-token.txt" \
  -t local/secret-mount-demo:lab "$SECRET_LAB"

docker run --rm --network none --read-only \
  --cap-drop ALL --security-opt no-new-privileges \
  local/secret-mount-demo:lab

docker image history --no-trunc local/secret-mount-demo:lab
docker image inspect local/secret-mount-demo:lab \
  --format '{{json .Config.Env}}'
~~~

**Expected outcome:** the build step observes the mounted file; the final container sees no `/run/secrets/build_token` from build time. History shows the secret ID and command, **without recording the dummy token's value** because the command neither echoed nor copied it.

This is a basic check, not proof that a production CI pipeline cannot leak: real build scripts can still read and write secrets elsewhere.

### 14.3. Cleanup

~~~bash
docker image rm local/secret-mount-demo:lab
printf 'Secret lab directory: %s\n' "$SECRET_LAB"
ls -la "$SECRET_LAB"
# Only after confirming this is your dedicated lab temporary directory:
rm -f -- "$SECRET_LAB/Dockerfile" "$SECRET_LAB/fake-token.txt"
rmdir -- "$SECRET_LAB"
~~~

Never run cleanup against shared caches or images. If builders create intermediate caches, manage them under builder retention policies rather than deleting system-wide caches in labs.

## 15. Practice C — Reviewing a Dockerfile and Predicting Where Data Persists

Given a **placeholder-only** Dockerfile—do not run or build:

~~~dockerfile
FROM alpine:3.20 AS builder
ARG BUILD_ACCESS_KEY
WORKDIR /src
COPY . .
RUN printf 'DEMO_TEMP_VALUE' > /tmp/temp.txt
RUN rm /tmp/temp.txt
RUN echo "compile..."

FROM alpine:3.20
COPY --from=builder /src/out/app /app
ENV APP_MODE=production
USER 10001
CMD ["/app"]
~~~

Learners classify:

| Data / Behavior | Where Can It Appear? | Why Review It? |
|---|---|---|
| `BUILD_ACCESS_KEY` passed via `ARG` | Build metadata/command usage, logs, attestations, or caches per pipeline | `ARG` is not designed for secrets |
| `COPY . .` | Builder layer and cache; can reach final if built artifact captures data | Lacks explicit `.dockerignore` |
| `DEMO_TEMP_VALUE` | Builder layer creating the file and command history | Deleting later does not purge earlier layer |
| `/src/out/app` | Final layer, if build produces that file | Binary could embed configs/secrets |
| `APP_MODE=production` | Image config/env | Non-sensitive if merely an operating mode |
| `USER 10001` | Image config | Reduces runtime privileges, yet does not erase layer data |

**Discussion question:** does the final image directly include the builder's intermediate layers? Normally no when stages are separate and only the output is copied; yet builder layers, caches, and logs can still persist on build hosts or remote caches. Distinguish **final artifact** from **build infrastructure**.

## 16. Designing CI Gates for Layers and History

### 16.1. Phase-by-Phase Policy

| Phase | Proposed Gate | Minimum Evidence |
|---|---|---|
| Pre-build | Repo secret scan, Dockerfile lint, `.dockerignore` review | Commit SHA, rule version, violation list |
| Build prep | Specify approved base digest, deliver secrets via dedicated channel | Digest, build identity, secret reference ID without value |
| During build | Restrict CI privileges, network egress, log redaction, cache scope | Redacted CI logs, builder policy |
| Post-build | Secret scan final rootfs **and accessible layers/history/config** | Artifact digest, scanner scope/version, findings |
| Supply chain | SBOM/provenance/signatures bound to exact output digest | Attestations and verification results |
| Pre-push/promote | Image policy, deny untrusted registries, review findings | Approval, scan, policy decision |
| At deploy | Run only approved artifacts; verify image digest, root/non-root | Admission logs, PodSpec, `imageID` |
| Post-deploy | Monitor artifact drift, runtime secrets, and mounts | Runtime telemetry, log retention |

### 16.2. Illustrative Governance Rule Set

~~~yaml
# Design pseudo-policy only, NOT a specific tool's schema.
image_data_retention_policy:
  dockerfile:
    forbid_secret_literals: true
    forbid_credentials_in_arg_or_env: true
    require_ignore_rules_for_sensitive_paths: true
    review_copy_all: true
  build:
    require_approved_base_digest: true
    require_ephemeral_secret_mounts: true
    restrict_builder_network: true
    isolate_cache_by_trust_boundary: true
  artifact:
    scan_final_filesystem: true
    scan_all_accessible_layers: true
    scan_history_and_config: true
    require_provenance: true
    require_signature_verification: true
  registry:
    scoped_push_pull_permissions: true
    audit_manifest_deletion: true
    retention_and_replication_inventory: true
  incident:
    revoke_exposed_credentials: true
    quarantine_affected_digests: true
    rebuild_from_clean_inputs: true
~~~

These rules form a **mental model**. CI platforms must translate them into concrete checks with positive and negative tests, verifying whether scanners inspect all layers and defining exception workflows for false positives.

### 16.3. Never Print Raw Findings Containing Secrets

When sensitive values are detected, reports should contain:

- Finding type, file path/layer identifier/history location.
- Artifact digest/platform and scanner rule/version.
- Triage status, severity, and owner.
- Partial redaction/fingerprint sufficient for internal correlation without re-exposing the secret.
- Ticket ID inside an access-controlled evidence store.

Never attach raw layer tars, plaintext tokens, full `docker inspect` JSON, or CI env dumps to public PRs.

## 17. Build Provenance, SBOMs, and Attestations Also Need Data Control

Supply-chain evidence is invaluable to prove **where an image was built, from what source, and with which packages**, yet creates additional stored metadata:

- **SBOM:** package names, versions, dependency trees, sometimes paths or metadata.
- **Provenance:** builder identity, source reference, invocation inputs, build parameters, timestamps.
- **Signature:** binds artifacts/attestations to trusted identities per policy.
- **CI logs:** executed commands, test statuses, debug output.

Under certain modes/tool versions, provenance may capture build parameters or internal source pointers. **Never assume all build args are exposed, nor assume nothing sensitive is exposed**; inspect real attestation configs and evidence read permissions.

Distinguish:

| Tool / Evidence | Question Answered | What It Does Not Prove |
|---|---|---|
| SBOM | Which components are in the artifact? | Absence of tokens in deleted layers |
| Provenance | How, by whom, and where was the artifact built? | Builder wasn't abused if trust was misplaced |
| Signature | Who endorsed the artifact under verification policy? | Artifact contents are free of vulnerabilities |
| Secret scan | Any suspect strings/patterns within scan scope? | All caches/exports scanned with zero false negatives |
| Layer archive inspection | Which files/bytes exist inside blobs? | Who downloaded them or whether exfiltration occurred |

Before sharing evidence externally, scrub internal URLs, repository identifiers, paths, and sensitive metadata.

## 18. Runtime Data, Writable Layers, and Volumes Differ from Built Image Data

### 18.1. Container Writable Layer

When running, runtimes provide a **writable layer** atop the image rootfs depending on the storage driver. Writing `/tmp/cache` modifies only this runtime layer, leaving the original image manifest unchanged.

Implications:

- Deleting/recreating containers wipes the writable layer; never store durable data there.
- Tools exporting/committing container state into images can bake runtime data into new artifacts; govern `commit`/export policies.
- Container logs, writable layers, and runtime snapshots may enter backups/forensic captures under separate retention policies.

### 18.2. Named Volumes and Bind Mounts

Secrets mounted from hosts or secret stores do not reside in image layers. Still, risks remain:

- Apps or attackers can read them within process privileges.
- Data may be copied from mounts into writable layers or logs.
- Volumes/bind mounts may be backed up or replicated unexpectedly.
- Sockets/runtime APIs may be over-exposed.

Kubernetes `readOnlyRootFilesystem: true` blocks arbitrary rootfs writes yet **does not make mounted volumes read-only**. Audit every `volumeMounts.readOnly`, ownership, SELinux/AppArmor context, and app behavior.

### 18.3. Runtime Secret Injection

Best practice is **never baking secrets into images**, injecting them at runtime via workload identity through secret managers/Kubernetes Secrets/CSI or approved mechanisms. However:

- Kubernetes Secrets are not automatically end-to-end encrypted unless the cluster is configured for it.
- Mounted files still have owners/modes, permissions, and lifetimes.
- Secret env vars appear in process environments and privileged debugging views.
- Apps must support secret rotation; updates do not auto-reload by default.
- Logs and metrics must never leak secret values.

Runtime injection shifts secret protection out of the image supply chain into **workload access management**, without removing the duty to protect data.

## 19. How Image Layers Affect CVE Scanning

### 19.1. "Deleted" Packages and Scanner Scope

One CVE scanner inspects the final merged filesystem and package database, while another inspects individual layers or SBOMs. When a package is installed in an early layer and removed in a later layer:

- Runtime no longer exposes that package in the merged filesystem.
- The earlier layer blob still holds its bytes.
- CVE triage must consider **which object is being assessed**: runtime execution surface vs. extractable bytes in pulled/exported blobs.

Never collapse everything into one raw "image CVE count." Security reviews distinguish **exploitable runtime packages** from **data/secrets retained in historical layers**. A package absent from merged rootfs is rarely a live runtime RCE vector, whereas credentials in old layers remain active exposure incidents.

### 19.2. Multi-Stage Changes Scanning Scope

With multi-stage builds:

- Final images include only layers inherited by the final stage plus copied outputs.
- Builder images/caches can still linger in build infrastructure.
- Final image SBOMs do not automatically describe the full build toolchain.

Maintain at least two policies: **runtime image policy** and **builder supply-chain policy**. Never scan only the final image while ignoring builder sources or remote caches.

### 19.3. Base Images Have Their Own History

Pulled base images carry publisher-built layers and metadata. If a publisher updates a tag, digests change. Digest pinning fixes the exact object, yet does not guarantee it is secret-free or supported.

Tie layer/history checks into **base selection, rebuild triggers, and registry approvals**.

## 20. Incident Response When a Secret Is Found in a Released Image

This is a **real security incident**, not just a lint warning.

### 20.1. Triage

1. Confirm whether the secret is real or a placeholder, its credential type, and active privileges.
2. **Never copy raw secret values**; log location, rule, and controlled fingerprint.
3. Identify affected digests, image indexes, platforms, tags, registries, and repositories.
4. Trace builds, releases, and deployments using the artifact.
5. Check whether the credential remains active, its read/write scope, and any signs of abuse.

### 20.2. Immediate Containment

- Rotate/revoke the credential commensurate with severity; never wait for registry garbage collection.
- Block or quarantine affected digests across pipelines, registries, and admission where supported.
- Halt deploying the exposed image to new workloads.
- Tighten pull permissions and check access logs—never treat current restrictions as proof no one pulled earlier.
- Check other systems sharing that credential, including CI/CD and cloud accounts.

### 20.3. Eliminate the Leak Source

Audit Dockerfiles/source/build scripts, `.dockerignore`, base images, secret delivery, caches, and logs. Fix by **removing sensitive data from build inputs/steps completely**.

Example remediations:

- Replace `COPY secret-file` with controlled BuildKit secret mounts.
- Strip secrets from `ENV`/`LABEL` and command literals.
- Minimize build contexts.
- Separate builders and runtime stages; audit artifact outputs and cache exports.
- Never push temporary/intermediate images containing sensitive data.

### 20.4. Rebuild and Verify

1. Use clean source/CI environments and trusted base digests.
2. Build new artifacts with proper secret handling.
3. Scan **every relevant surface**: final rootfs, layers, history, config, and cache exports as needed.
4. Generate SBOMs/provenance and verify publisher/builder identities.
5. Push/promote new digests via audited policies.
6. Roll out and verify all replicas/init/sidecar/Job/CronJob workloads switched to the new digest.

Crucially, **never reuse old tokens** even after the new artifact is spotless.

### 20.5. Cleaning Copies and Documenting Residual Limits

| Copy Location | Action | Level of Certainty |
|---|---|---|
| Primary registry | Delete references/manifests and run GC per registry capabilities | Verifiable only within managed registries |
| Mirrors/replicas | Notify owners, verify cleanup/retention | Track each location individually |
| Developer machines | Instruct targeted local image/cache cleanup; avoid reckless global prunes | Hard to confirm across all machines |
| Shared CI builders | Locate and safely purge affected caches | Avoid wiping unrelated pipeline caches |
| Build logs/artifacts | Restrict access, enforce retention/cleanup procedures | Copies may remain in backups or archives |
| Kubernetes nodes | Verify new workloads/runtime refs; purge stale node caches with approval | Nodes may briefly hold unreferenced blobs |
| Backups/offline exports | Flag/purge per retention, access controls, and legal rules | Cannot guarantee wiping every offline copy |

Never claim risk is zero just because a tag was deleted. Close the incident only when **credentials are rotated, the root cause is fixed, clean artifacts are rolled out, and residual exposure is documented and monitored**.

## 21. Pre-Production Image Review Workflow

### 21.1. Minimize Data Entering Images

- Build contexts hold only required files.
- Dockerfiles use selective `COPY` instead of `COPY . .` where repos carry sensitive assets.
- Zero secrets in `ARG`, `ENV`, labels, paths, URLs, or script parameters.
- Builders never pull unverified arbitrary artifacts.
- Multi-stage outputs copy only strictly needed binaries/runtime assets.
- Images run non-root without unneeded shells/debug tools.

### 21.2. Integrating into Registries and Admission

For Kubernetes environments:

1. Registries restrict pushes to approved CI identities, locking down tag/digest edits.
2. Deployments and release records store exact digests rather than relying solely on mutable tags.
3. Admission policies verify provenance/signatures and reject unauthorized digests.
4. Kubernetes Pod Security/`securityContext` restricts runtime privileges, yet **never replaces layer secret scanning**.
5. Runtime telemetry monitors file reads, anomalous processes, egress, and secret access.

**A non-root Pod with `RuntimeDefault` seccomp and read-only rootfs can still run an image carrying leaked credentials in an old layer.** Controls address distinct risks.

### 21.3. Evidence Retained per Release

| Evidence | Why Needed? |
|---|---|
| Commit and Dockerfile/context policy | Locate sources of data leaks |
| Base image digest | Identify exact inherited layers |
| Final manifest/index digest | Identify exact released artifact |
| Image config/history review | Spot sensitive commands/env/labels |
| Layer-aware scan results | Ensure coverage spans files deleted in later layers |
| Redacted secret scan report | Enable triage without re-exposing secrets |
| SBOM and CVE scans | Assess packages/dependencies and support status |
| Provenance and signature checks | Trace build and publisher identity |
| CI/remote cache policies | Know where intermediate layers persist |
| Deployment `imageID`s and rollout times | Prove which artifacts actually executed |

## 22. Capstone Exercises: Approve Deployment or Block?

### Scenario A — Token Found in an Old Layer

Final rootfs lacks the token file, yet a layer scanner flags a valid-format private key inside the pushed image.

**Decision:** block deployment and start triage; treat the secret as potentially exposed, rotate/revoke after confirmation, rebuild from clean inputs, and audit registries/mirrors/caches/logs and any versions sharing that secret. Never approve just because `docker run ls` shows no file.

### Scenario B — `ARG` Receives a Secret from CI

Dockerfile defines `ARG API_KEY` to query a private registry, CI masks the value in logs, and the team assumes it is safe.

**Decision:** never treat masking as a guarantee. Switch to scoped secret mounts/workload identity; audit image history, provenance, caches, and logs; rotate if the value may have leaked.

### Scenario C — Base Image Holds a Sensitive File

The team made no suspicious `COPY`, yet scanning the final image uncovers a vendor config file holding a token inside the base.

**Decision:** verify the base digest, notify the vendor, stop using affected digests, adopt a trusted replacement base, and assess scope and credential exposure. Never try patching via `RUN rm` in downstream Dockerfiles.

### Scenario D — BuildKit Secret Mount Used Properly

Pipeline passes a secret via BuildKit secret mount; build command reads it solely to authenticate a private artifact without echoing or copying. Final image and history scans find no secret.

**Decision:** positive signal, yet still audit package manager caches, remote caches, build logs, artifact outputs, and builder privilege policies. Never assume absolute safety without checking.

### Scenario E — Container Writable Layer Holds Secrets

The image is clean, yet at runtime the app copies a Kubernetes Secret into a file inside the writable rootfs as a cache.

**Decision:** this is a **runtime data leak**, not necessarily inside the image manifest. Fix the app so it never persists secrets outside managed mounts, inspect snapshots/logs/backups, enforce read-only rootfs, and rotate secrets if exposed.

### Scenario F — Faulty Tag Deleted

DevOps deletes tag `release-old` after finding a token and announces "all layers are deleted."

**Decision:** insufficient. Check whether manifest digests remain referenced, registry GC/retention, mirrors, caches, offline exports, nodes, and credential rotation. Record clearly what is verified deleted vs. unverified.

## 23. Dangerous Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "`RUN rm` deletes secrets from the image." | Only hides paths in the merged filesystem; older layers can retain bytes. |
| "I `COPY`ed a secret and deleted it in the next command so it's fine." | `COPY` created a layer containing the data; keep secrets out of images entirely. |
| "Docker history shows full contents of all layers." | History describes build steps; inspect layer blobs/configs directly. |
| "One Dockerfile instruction equals exactly one layer." | Metadata instructions and BuildKit optimizations alter the mapping. |
| "`ENV` exists only at build time." | `ENV` persists in image config and enters runtime containers. |
| "`ARG` is a safe way to pass secrets." | Build args can surface in metadata/history/caches/logs/attestations. |
| "`.dockerignore` scrubs secrets from Git history." | Ignore rules affect build contexts only, never Git history. |
| "Multi-stage guarantees builder secrets never leak." | Builder caches/logs and built outputs can still carry secrets. |
| "BuildKit secret mounts make leaks impossible." | Commands inside `RUN` can still print, copy, or exfiltrate mounted secrets. |
| "Deleting a tag deletes all blobs." | Manifests/layers can linger via other refs, mirrors, retention, or caches. |
| "Scanning the final filesystem catches deleted files." | Verify whether scanners actually inspect historical layers/whiteouts. |
| "A signed image cannot contain secrets." | Signatures verify identity under trust policy, not automatic secret absence. |
| "A clean SBOM means zero leaked credentials." | SBOMs inventory components, not comprehensive secret checks. |
| "Rootless and non-root prevent pullers from viewing layers." | Pulling/exporting images lets authorized readers inspect blobs regardless of runtime UID. |
| "Running prune on my laptop revokes pushed secrets." | Registry, mirror, and remote copies remain intact. |

## 24. Review Questions

**Q1.** Why are `COPY private-key.pem /tmp` followed by `RUN rm /tmp/private-key.pem` insufficient?  
**Hint:** `COPY` creates a filesystem layer holding the file; `RUN rm` in another layer normally adds only a whiteout hiding it from the final rootfs.

**Q2.** What risks can `docker image history` uncover?  
**Hint:** Traces of build commands, internal paths, and suspect flags; yet cannot replace inspecting layer blobs and other metadata.

**Q3.** How does `ENV TOKEN=...` differ from `ARG TOKEN`?  
**Hint:** `ENV` persists into image/runtime configuration; `ARG` is build-scoped, yet still unsafe for secrets as it can surface across metadata/build artifacts.

**Q4.** If the final image uses multi-stage with only `COPY --from=build /out/app`, is a secret `COPY`ed into the builder guaranteed gone?  
**Hint:** No. While the final image omits builder layers, builder caches, CI logs, remote caches, or the built output may still retain data.

**Q5.** How does a secret mount differ from `COPY`?  
**Hint:** Secret mounts supply temporary files during a `RUN` step without becoming a filesystem layer; `COPY` writes context/stage files directly into a filesystem layer.

**Q6.** What precaution applies to `docker image inspect --format '{{json .Config.Env}}'`?  
**Hint:** Output can expose misconfigured sensitive env values; run/store strictly within authorized scopes with redaction.

**Q7.** Does a scanner finding zero secrets on the final rootfs prove lower layers are clean of deleted files?  
**Hint:** Not yet. Verify scanner scope and whether individual layer blobs and history/config were inspected.

**Q8.** Is an OCI image index digest always identical to a platform manifest digest?  
**Hint:** No. An index points to multiple child manifests; verify the exact platform and digest type.

**Q9.** When a real token is found inside a pushed image, what is the priority order of response?  
**Hint:** Triage scope, rotate/revoke credentials, block artifacts, fix leak source, clean rebuild, roll out new digest, clean registries/caches/mirrors, and record unverified copies.

**Q10.** Why does deleting a tag not guarantee layers vanish?  
**Hint:** Other manifests/digests may reference the same blobs; registry GC/retention, mirrors, node caches, and offline copies operate independently.

**Q11.** Does a shell-less, non-root image guarantee zero secrets in its history?  
**Hint:** No. Runtime privileges and build history are separate boundaries.

**Q12.** Does changing `COPY . .` to `COPY app/ /app/` eliminate all data retention risk?  
**Hint:** It narrows copied context, yet you still must audit bases, build scripts, fetched dependencies, metadata, caches, logs, and outputs.

## 25. Checklist for Designing Images Free of Unintended Sensitive Data

### Source and Build Context

- [ ] Never commit credentials, private keys, or tokens into repositories.
- [ ] Maintain `.dockerignore` and test rules against actual build contexts.
- [ ] Review all `COPY`/`ADD` instructions, especially `COPY . .` and multiple build contexts.
- [ ] Zero secret literals in Dockerfiles, shell scripts, build args, `ENV`, or labels.
- [ ] Verify publisher/base image digests before inheriting layers.

### Build and Cache

- [ ] Use secret mounts/SSH mounts or appropriate identity mechanisms, never `ARG`/`ENV` for secrets.
- [ ] Build commands never echo/copy/cache secrets or send them to untrusted endpoints.
- [ ] Builders operate with least privilege, accessing only strictly needed secrets.
- [ ] Multi-stage copies only required artifacts; builder caches are isolated.
- [ ] Remote caches enforce IAM/retention and never export layers containing sensitive data.
- [ ] CI logs are redacted; debug modes never dump env vars or credentials.

### Artifact Inspection

- [ ] Identify manifest/index digests and all published platforms.
- [ ] Audit image config/history, `Env`, labels, and Dockerfile build steps.
- [ ] Secret scans cover lower/historical layers where applicable.
- [ ] Run CVE scans and generate SBOMs, without substituting them for secret scans.
- [ ] Provenance/signatures enforce trust policies and expose no unintended sensitive metadata.
- [ ] Artifacts are digest-pinned and promoted only after passing verification.

### Registry and Deployment

- [ ] Pull/push rights, retention, immutability, mirrors, and GC are actively managed.
- [ ] Sensitive image pull access is restricted strictly to required principals.
- [ ] Admission verifies image digests/identities per platform capabilities.
- [ ] Containers run non-root, drop capabilities, and use read-only rootfs where compatible.
- [ ] Runtime secrets come via managed mechanisms with scoped permissions and log protection.
- [ ] Workloads verified running the exact reviewed digest, not just tags.

### Incidents and Revocation

- [ ] Credential rotation/revocation runs before cleanup.
- [ ] Inventory maintained of copy locations: registries, caches, mirrors, hosts, backups, CI artifacts.
- [ ] Runbooks ready to quarantine digests and rebuild from clean inputs.
- [ ] Evidence collected for new rollout, post-replacement monitoring, and residual risks.
- [ ] Never claim complete data deletion solely from `RUN rm`, squashing, tag deletion, or local prunes.

## 26. References

Cross-check sources against your exact deployed builder/registry/runtime versions:

1. [OCI Image Specification](https://github.com/opencontainers/image-spec) — image manifests, indexes, configs, layers, whiteouts, and content descriptors.
2. [Docker — Dockerfile reference](https://docs.docker.com/reference/dockerfile/) — `FROM`, `COPY`, `ADD`, `RUN`, `ARG`, `ENV`, multi-stage, and mounts.
3. [Docker — Understanding image layers](https://docs.docker.com/get-started/docker-concepts/building-images/understanding-image-layers/) — filesystem layers and history.
4. [Docker — Building best practices](https://docs.docker.com/build/building/best-practices/) — avoiding unneeded data, caching, and structuring Dockerfiles.
5. [Docker — Build secrets](https://docs.docker.com/build/building/secrets/) — BuildKit secret mounts and SSH mounts.
6. [Docker — Build context](https://docs.docker.com/build/concepts/context/) — context contents and `.dockerignore`.
7. [Docker — Cache storage backends](https://docs.docker.com/build/cache/backends/) — local/remote build caches and export scopes.
8. [Docker — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/) — isolating builders from runtime artifacts.
9. [Docker — docker image history](https://docs.docker.com/reference/cli/docker/image/history/) — inspecting image history.
10. [Docker — docker image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/) — inspecting image configuration.
11. [Docker — Docker build attestations](https://docs.docker.com/build/metadata/attestations/) — provenance and SBOMs.
12. [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — image references, digests, and image pull policies.
13. [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — delivering secrets to workloads and their limitations.
14. [OWASP — Docker Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html) — image/runtime security practices.

## 27. Summary: Hiding from View Does Not Erase from the Artifact

OCI images comprise **immutable filesystem layers and metadata carrying their own history**. A file invisible when a container runs can still have bytes sitting in earlier layers, archives, caches, or registry copies. `docker history` can reveal which step introduced sensitive data, yet never replaces layer blob analysis.

Safe workflow to remember:

1. **Keep secrets out of images from the start.** Control Dockerfiles, source, build contexts, and metadata; use BuildKit secret/SSH mounts properly.
2. **Pass only needed artifacts into the final image.** Multi-stage builds, trusted bases, non-root execution, minimal runtime; audit builder caches and outputs.
3. **Inspect the right objects.** Final rootfs, layer contents, image history/config, SBOMs, provenance, CI logs, and registries each have distinct blind spots.
4. **Govern everywhere copies reside.** Tags, digests, remote caches, mirrors, backups, hosts, and runtime volumes have independent lifecycles.
5. **On exposure, revoke before cleaning.** Rotate/revoke credentials, quarantine artifacts, rebuild cleanly, roll out new digests, verify outcomes, and log unverified copies.

For **DEVSECOPS_CONTAINER_SECURITY**, secure image design goes beyond shrinking size and scanning CVEs. It also means **proving what data entered the build, what data lingers in layers/history/caches, who can access the artifact, and how the organization responds if a secret is ever released**.
