# Build Cache Poisoning Risks and External Cache Sources

In container development workflows, **build cache** is commonly viewed as an accelerator: if a build step has not changed, the system tries to reuse an existing result rather than running it again. This optimization is valuable for time-consuming tasks like installing dependencies, compiling, and creating multi-architecture images. Yet a security question arises: **if cached data was produced by an untrusted person, CI job, or registry, how far can we trust the reused result?**

Within the **Build Security** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module, this lesson examines **build cache poisoning** risks, external cache sources, and designing verification flows before consuming cache. This fits within container security across image design, vulnerability scanning, SBOM, registry protection, secret management, Linux privilege limits, Kubernetes policies, runtime monitoring, and incident response. Build cache is treated as a **supply-chain input requiring clear trust boundaries**, not merely a performance optimization.

> **Core principle:** Cache can speed up builds, yet must never serve as a shortcut bypassing origin, access controls, dependency checks, vulnerability scanning, or release approvals. **Import cache solely from an appropriate trust boundary; export only what is permitted to be shared; and verify the final artifact independently of whether cache hit.**

Examples use **hypothetical** repositories, registries, CI systems, and digests. Values like `registry.example.test`, `<DIGEST_DA_XAC_MINH>`, and `<CI_ID>` are not real endpoints or artifacts. Execute build/registry commands only in authorized environments; never grant rootful Docker sockets, production credentials, or shared cache write access merely for experimentation.

## Learning Objectives

After this lesson, learners can:

1. Explain BuildKit layer cache, cache mounts, inline/registry/local/CI remote caches, and distinguish them from dependency caches, image registries, and build artifacts.
2. Describe which inputs determine a cache hit or invalidation, and understand the limits when package managers, networking, secrets, and time are not fully captured in cache keys.
3. Model the conditions required for cache poisoning or cache contamination to alter build outputs; determine **who can write, who can read, and which job trust tier consumes the cache**.
4. Distinguish untrusted cache, compromised cache, stale cache, and data-leaking cache; understand why a valid digest does not prove a cache source is trusted.
5. Analyze differences between `mode=min`/`mode=max` exports, multi-branch shared caches, and `RUN --mount=type=cache`.
6. Design CI/CD separating untrusted pull request caches from releases, enforcing registry/IAM limits, signing and storing provenance for final images, and running post-build vulnerability/SBOM checks.
7. Conduct safe labs testing cache hits, cache invalidation, and cache isolation in authorized environments; draft a runbook for suspected cache poisoning.

## 1. What Is Build Cache? Distinguishing Cache Types Before Assessing Risk

### 1.1. Why Do Builders Need Cache?

Suppose a Dockerfile installs packages and compiles code:

~~~dockerfile
# Conceptual example; BASE_IMAGE must be passed as an approved digest.
ARG BASE_IMAGE
FROM ${BASE_IMAGE} AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN go build -o /out/server ./cmd/server
~~~

If source code changes in a single application file while `go.mod`/`go.sum` stay untouched, the builder can reuse previous dependency-related or earlier step results. Not every line of the Dockerfile has to run from scratch.

However, `go mod download` also depends on module registries/proxies, dependency contents, and network conditions. **A cache hit indicates the builder believes a result can be reused**—it does not by itself prove those dependencies came from a trusted publisher or were not altered in an earlier build.

### 1.2. Cache Types Often Conflated

| Type | Example | Purpose | Security boundaries to evaluate |
| --- | --- | --- | --- |
| **Instruction/layer cache** | Result of a `RUN` or `COPY` step in the build graph | Avoid re-executing equivalent steps | Who produced the result, cache key, layer/artifact contents |
| **BuildKit cache mount** | `RUN --mount=type=cache,target=/root/.cache/go-build` | Retain writable temporary data across commands/builds | Who shares mount access, `id`, permissions, data contamination |
| **Dependency/package cache** | npm cache, pip wheel cache, Maven `.m2`, Go build/module cache | Avoid re-downloading or recompiling dependencies | Package hashes/signatures, lockfiles, cache paths, download sources |
| **Remote build cache** | `--cache-from type=registry,...`, CI cache backend | Import build results from other jobs/machines | Push/pull rights, provenance, integrity, tenant isolation |
| **Inline cache metadata** | Cache metadata attached to an image | Help builders reuse results | Who controls the image and metadata, whether image origin is verified |
| **Runner/workspace cache** | CI system cache directory | Reuse data across jobs | Branch/PR permissions, shared runners, cache keys |
| **Final image/registry artifact** | `repo@sha256:...` | Distribute production images | Signatures, SBOM, provenance, registry IAM, admission |

Each type has distinct import/export mechanics, controls, and retention. **Do not assume** everything inside `RUN --mount=type=cache` is automatically exported to remote layer cache via `--cache-to`; cache mounts follow separate lifecycles depending on builder/backend. Conversely, `mode=max` can export intermediate layer results even when those layers do not appear in the final image's filesystem.

### 1.3. A Cache Hit Differs from Using a Signed Image

When a builder prints `CACHED`, that is a caching decision made against its build graph and available metadata. A final image signed post-build is a distinct artifact: the signature verifies who signed the final digest, yet **does not automatically certify** that every imported cache record came from a trusted source.

Three questions must be verified independently:

1. **Content identity:** does this object/layer/cache result match the referenced digest?
2. **Source trust:** which principal/pipeline created and was authorized to publish that cache?
3. **Release trust:** does the final image produced from cache satisfy image source, dependency, provenance, SBOM/CVE, and testing policies?

## 2. How Does BuildKit Decide Whether to Reuse Results?

### 2.1. Cache Keys Are Part of a Computation Model

Builders typically build a graph of operations: `FROM`, `COPY`, `RUN`, build args, and related mounts/inputs. A result can be cached when the inputs used by the builder to identify the result **match an existing cache record**. Exact rules depend on the builder, Dockerfile frontend, operation type, and version.

Do not treat cache keys as complete checksums of **every external truth**. Specifically:

- `RUN apt-get update` does not necessarily re-execute merely because the package repository published updates.
- Response contents from a URL or changes at an external service do not automatically enter the cache key unless the Dockerfile declares a mechanism for them.
- For `COPY`/`ADD`, builders inspect contents and relevant metadata; file modification time alone generally does not invalidate cache under common BuildKit semantics.
- Secrets supplied via `RUN --mount=type=secret` do not automatically invalidate cache when **the secret value** changes.
- Cache mounts are mutable workspaces used by tools inside `RUN`; never treat all bytes inside a cache mount as clean, hashed, pinned inputs.

### 2.2. Why Can a Step Receive a Cache Hit Even After External Data Changes?

Example:

~~~dockerfile
# Update ANTI-PATTERN: separate step with no changing input.
RUN apt-get update
RUN apt-get install -y curl
~~~

When re-running the same build graph, the builder can reuse the `RUN apt-get update` result without contacting the repository. The next step may use stale metadata or be cached independently. Running at a later time **does not guarantee** package lists are refreshed.

On Debian-derived images, it is standard practice to combine index updates and package installation in one `RUN` using managed repositories/versions/sources:

~~~dockerfile
# Pattern example, packages/snapshots not yet pinned; update policy still needed.
RUN apt-get update && \
    apt-get install -y --no-install-recommends ca-certificates && \
    rm -rf /var/lib/apt/lists/*
~~~

Combining avoids some stale-metadata bugs when modifying the package list in that instruction, **yet does not automatically trigger rebuilds whenever a CVE or repository update occurs**. Scheduled rebuilds, digest updates, and suitable dependency/snapshot policies are still required.

### 2.3. Cache Invalidation Propagates Through the Graph

If an upstream operation changes, downstream operations depending on its output may need to re-run. Example:

~~~mermaid
flowchart TD
    BASE["FROM base@digest"]
    DEPS["COPY lockfile / dependency manifests"]
    INSTALL["RUN install dependencies"]
    SRC["COPY source"]
    BUILD["RUN build app"]
    OUT["Final artifact"]
    BASE --> DEPS --> INSTALL --> SRC --> BUILD --> OUT
    CHANGE["Source change"] -.-> SRC
    LOCK["Lockfile change"] -.-> DEPS
~~~

In this model, editing source code generally avoids reinstalling dependencies when earlier inputs stay unchanged. Yet dependency caches still require integrity controls, package source validation, and access controls. **Cache reduces duplicate work**—it does not shift dependency-verification responsibility onto the builder.

### 2.4. Difference Between Stale Cache and Poisoned Cache

- **Stale cache:** old result legitimately created earlier that now lacks patches or no longer meets requirements.
- **Accidental contamination:** unintentionally mixing caches across branches/platforms/tenants, causing wrong build outputs without an attacker.
- **Poisoned cache:** an actor deliberately manipulates cached results, records, or data so the builder reuses unexpected content to alter outputs, bypass checks, or impact security.
- **Compromised cache backend:** unauthorized actors/credentials control cache refs, objects, or access policies.
- **Cache data leakage:** sensitive artifacts/logs/intermediate layers/metadata exported or read through cache.

Do not conflate these scenarios. An unexpected cache hit may be a bug or misconfiguration rather than an attack; require evidence before drawing conclusions.

## 3. Threat Model for Cache Sources

### 3.1. What Assets Must Be Protected?

| Asset | If cache is controlled/read improperly | Evidence and controls |
| --- | --- | --- |
| Application binaries | Output bytes differ from reviewed source/build | Build provenance, artifact digests, testing, and reproducibility checks |
| Package dependencies | Packages or toolchains deviate from lockfiles | Integrity hashes, signed metadata, trusted registries, SBOM |
| Build layers | Layers carry unwanted code/config files | OCI digests, image scans, trusted cache writers, and audits |
| CI credentials | Tokens/SSH keys/cloud secrets exposed via layers/cache | Secret mounts, redaction, token scoping, revocation/audits |
| Builder/workspace | Untrusted job accesses release job's data or cache | Runner isolation, cache namespaces, IAM |
| Registry/cache store | Cache ref overwritten, objects deleted, or improper retention | Protected refs, audit logs, scoped push/pull, backups |
| Release image | Final digest signed despite unapproved materials | Input policies, trusted builders, provenance, final verification |
| Kubernetes workloads | Containers run unintended images | Image digest pinning, admission, runtime inventory |

### 3.2. Actors and Preconditions

An actor may be:

- A contributor opening a pull request from an untrusted fork or branch.
- Another repository/team sharing a runner or cache namespace.
- A CI job compromised by a dependency or build script.
- Someone holding push access to a registry cache ref or CI cache settings.
- An external cache service operator whose permission model conflicts with policy.
- A misconfiguration promoting staging/PR cache into releases.

An actor **cannot automatically poison a cache merely by knowing its name**. They typically need the ability to write objects/cache records, steer which cache the pipeline selects, control build inputs generating the cache, or exploit a builder/backend flaw. Risk assessments must specify the **concrete permission path** and **which workflow trusts that cache**.

### 3.3. Typical Trust Boundary

~~~mermaid
flowchart LR
    PR["Untrusted PR / contributor"]
    PRCI["PR build job"]
    PRCACHE["PR cache namespace"]
    MAIN["Protected main / release job"]
    RELCACHE["Protected release cache"]
    SIGN["Signing + registry publish"]
    REG["Release artifact registry"]
    RUN["Production runtime"]
    PR --> PRCI --> PRCACHE
    MAIN --> RELCACHE
    RELCACHE --> MAIN
    MAIN --> SIGN --> REG --> RUN
    PRCACHE -. "Do not import into protected release" .-> MAIN
~~~

The dotted line marks a **boundary that policy should block**: cache produced by jobs running untrusted PR code must never automatically feed release jobs holding signing/registry credentials. CI platforms implement different cache-sharing semantics; review actual effective permissions per provider and configuration rather than relying solely on key names.

### 3.4. Essential Questions During Review

1. **Who can write to the cache?** Which users, CI jobs, branches, runners, repositories, or service accounts?
2. **Who imports the cache?** Pull requests, development, protected main, releases, production rebuilds?
3. **Is cache namespaced by trust level?** Are repo, branch, platform, environment, builder version, and target artifact separated?
4. **What protects integrity?** Content digests, registry permissions, signatures/attestations if genuinely enforced by policy?
5. **What protects authenticity?** Did the cache originate from a trusted builder/CI, or merely a mutable `cache:latest` ref?
6. **What does the cache store?** Final layers, intermediate stage layers, package caches, generated binaries, logs, metadata?
7. **Who can read it?** Can a fork PR read release intermediate layers?
8. **What happens if cache is unavailable?** Does CI safely fall back to a cold build, or skip verification?
9. **How do we detect and recover?** Registry audits, cache retention, build materials, re-scanning, independent rebuilds?

### 3.5. Defensive Attack Tree

~~~mermaid
flowchart TD
    ROOT["Release consumes untrusted cache result"]
    A["Actor controls cache or output of cache-writing job"]
    B["Protected job configured to import that source"]
    C["Cache record/data affects build graph"]
    D["Missing output/materials verification"]
    ROOT --> A
    ROOT --> B
    ROOT --> C
    ROOT --> D
    X["Defenses: IAM, namespaces, policies, isolated builders"]
    Y["Defenses: scan/attest/test/rebuild comparison"]
    A -.-> X
    B -.-> X
    C -.-> Y
    D -.-> Y
~~~

A severe risk usually requires **multiple simultaneous conditions**. Content-addressing detects bit flips against a hash, yet **does not stop** an authorized writer from publishing a new malicious payload with its own valid digest. You must control **cache publisher origins and permissions**, not checksums alone.

## 4. External Cache Sources in Docker BuildKit and CI

BuildKit supports multiple cache import/export backends depending on Buildx version, builder driver, storage backend, and CI platform. Not all backends are available everywhere; before adopting one, verify **actual support, access controls, sharing scope, and artifact retention**.

### 4.1. Registry Cache

A common syntax example (use only when registries/credentials belong to an authorized lab or approved system):

~~~sh
# Paths are illustrative only; replace with real registries and images.
docker buildx build \
  --cache-from type=registry,ref=registry.example.test/cache/orders-api:main-amd64 \
  --cache-to type=registry,ref=registry.example.test/cache/orders-api:main-amd64,mode=max \
  --tag registry.example.test/apps/orders-api:<RELEASE_TAG> \
  --push .
~~~

Here:

- `--cache-from` specifies where cache records are imported from.
- `--cache-to` specifies where cache is exported post-build.
- `ref=...` is a reference name in the cache registry, **mutable by anyone holding push permissions**.
- `mode=max` can export more intermediate build results than `mode=min`.
- `--tag`/`--push` pertain to the **final image**, not proof the cache was verified.

This command is **not yet a secure pipeline**: it lacks publisher authentication, IAM policies, digest checks, scans/attestations, CI permissions, platform settings, and cache ref protection. Do not run verbatim; `<RELEASE_TAG>` is a placeholder. Specifically, never allow untrusted PRs to write to a cache ref that releases import.

### 4.2. Inline Cache

Inline cache embeds cache metadata into data distributed alongside the image as supported by the builder. Importing cache from that image means trusting the associated **image origin and cache metadata**. Some BuildKit/Buildx setups support:

~~~sh
# Orientation syntax; use in authorized pipelines when backend supports it.
docker buildx build \
  --cache-to type=inline \
  --tag registry.example.test/apps/orders-api:<RELEASE_TAG> \
  --push .
~~~

Under common semantics, inline cache fits minimal image-result caching; deeper intermediate caching typically needs dedicated backends. Verify builder versions and matching import syntax. The fact that an image bears a signature does not mean a consumer actually verified that signature before importing cache; **policies must be enforced**, not merely documented.

### 4.3. Local Cache Directory

BuildKit can import/export cache via directories:

~~~sh
# Execute only inside an authorized lab workspace; never point to system directories.
docker buildx build \
  --cache-from type=local,src=./.build-cache \
  --cache-to type=local,dest=./.build-cache-export,mode=min \
  --tag orders-api:lab .
~~~

The example uses two distinct paths to illustrate import and export. In CI, verify which runner owns the directory, whether it gets uploaded via cache actions, and who can modify its contents. Never write to a shared cache directory holding critical data without governance.

Common risks:

- Multiple repos or tenants share a writable cache path.
- Jobs from untrusted branches run on the same runner and alter data reused by release jobs.
- Cache directories get archived/uploaded by CI without secret or artifact retention policies.
- Unsynchronized cache pruning/GC triggers availability errors, falling back to unverified builds.

### 4.4. CI Cache Backends Such as GitHub Actions

BuildKit/Buildx integrates with certain CI cache backends (such as `gha`), yet **token issuance and read/write scopes depend on the CI provider, repository, workflow, branch/ref, action version, and protection policies**. Never claim "PRs can never read main's cache" or "every branch can write main's cache" without checking real configuration.

Questions to ask:

1. Which namespace/key/scope is attached to the cache?
2. Are fork PRs permitted to **restore/import** cache from the default branch?
3. Can PRs **save/export** into the same scope read by protected releases?
4. Who can modify workflows/actions or export additional cache backends?
5. Are runners hosted ephemeral or self-hosted persistent? Do they share daemon/`buildkit` state?
6. Could cache keys and restore fallbacks accidentally pull caches across higher/lower trust tiers?
7. When tokens/permissions change, can old cache continue being used?

CI providers change cache behavior across versions and features; verify current docs and test in a sandbox repository rather than inferring from outdated YAML snippets.

### 4.5. Object Storage and Other Remote Backends

Some builders support caching via object storage like S3, Azure Blob, or custom backends. In those cases:

- Identify buckets/containers, regions/endpoints, IAM accounts, and trust zones.
- Partition upload/delete/list/get rights by repository, branch, and environment.
- Protect transport with TLS and at-rest encryption per policy.
- Configure object versioning, retention, lifecycle/garbage collection, and access auditing.
- Never share one credential across build caches, signing keys, secrets, and release artifacts.
- Track which cache ref/object maps to which build, platform, source commit, and builder version.

At-rest encrypted object storage can still store **malicious or sensitive data** if the pipeline exports improperly; encryption does not verify publisher trustworthiness.

### 4.6. Cache Source Comparison Table

| Source | Who can typically share it? | Prominent risks | Core controls |
| --- | --- | --- | --- |
| Local BuildKit state | Jobs sharing a builder/daemon | Cross-job contamination and cache GC | Builder isolation, rootless/permissions per conditions |
| Local directory | Jobs with filesystem permissions on path | Tampering, layer reading, overwrites | Per-repo dirs, ACLs, sandboxing, post-job cleanup |
| Registry cache | Principals with pull/push rights on ref | Mutable refs, broad IAM, exporting intermediate layers | Dedicated cache repos, immutable promotion or protected refs, audits |
| Inline cache | Consumers using the image as a cache source | Trusting unverified image/metadata | Image digest/signature policy, trusted origins |
| CI cache service | Workflows, branches, fork PRs per provider | Broad restore scopes, key collisions, token leaks | Tiering, reviewing provider semantics, environment protections |
| Object storage | Users/roles with bucket/prefix rights | Shared buckets, IAM, retention, object versioning | Prefix isolation, role-based IAM, audits, expiry |
| Dependency tool cache | Jobs sharing toolchains/paths | Package/toolchain contamination | Lockfiles, hash verification, provenance, cache segregation |

**Do not judge solely by backend type.** A tightly governed registry cache can be far safer than a local directory on a shared runner; conversely, a registry cache with wide push permissions can be more dangerous than an isolated per-job cache.

## 5. `mode=min` and `mode=max` Exports: Changing Data Exposure Scope

### 5.1. Two Export Modes

With certain cache exporters like registry/local, BuildKit supports modes commonly called:

- **`mode=min`:** exports cache results tied to the final image/layers as supported by the builder.
- **`mode=max`:** exports cache for more intermediate steps/stages, enabling deeper reuse in later builds.

`mode=max` can substantially cut build times, especially for multi-stage Dockerfiles. However, it also **expands what data may be persisted in the cache backend**. A stage holding compilers, private source, generated files, downloaded packages, or sensitive data can be exported as cache records/layers even though it never enters the final runtime image.

### 5.2. Multi-Stage Example Illustrating Exposure Surface

~~~dockerfile
# Illustrates data scope only; not meant to build verbatim.
ARG BUILDER_BASE
ARG RUNTIME_BASE
FROM ${BUILDER_BASE} AS builder
WORKDIR /src
COPY . .
RUN compile-app -o /out/server

FROM ${RUNTIME_BASE} AS final
COPY --from=builder /out/server /app/server
USER 10001:10001
ENTRYPOINT ["/app/server"]
~~~

The final image may hold only the runtime and binary, while the builder stage contains source, intermediate objects, and build tools. If a `mode=max` cache exporter stores those intermediate results in a registry with broad read access, **anyone allowed to pull cache can inspect intermediate data** depending on contents and export format.

**Decision:** do you need the speed gain of `mode=max`, is intermediate data sensitive, who reads the cache, and do you have a private backend with tight policies? `mode=min` shrinks exposure in many cases, yet **is not a DLP tool**: if a secret was written into a final layer or exported cache record, it can still leak.

### 5.3. Misconceptions About `mode=max`

| Claim | Accurate understanding |
| --- | --- |
| "The final image has no source, so cache cannot contain source." | Intermediate cache can store stages/layers absent from the final image. |
| "Using `mode=min` guarantees zero secret leakage." | If a secret entered the final image or metadata, risk persists. |
| "The cache registry is encrypted, so anyone reading it is safe." | IAM/visibility determines who can read; encryption does not sanitize bad data. |
| "Deleting a secret file in a later `RUN` suffices." | Secrets written in an earlier layer can remain in layers/cache. |
| "`--cache-to` only exports metadata, not contents." | Depending on exporter/mode, cache can reference or store layers and intermediate outputs. |

### 5.4. Choosing Modes by Trust Zone

- **Public/untrusted PRs:** never export to release cache repos; consider per-job/per-PR caches with restricted permissions, retention, and zero credentials.
- **Protected main:** may export to a dedicated cache writable solely by protected jobs; restrict who can read intermediate layers.
- **Release builders:** if `mode=max` is needed, prefer private backends with segregated IAM, auditing, and data-appropriate expiry.
- **Prod images:** sign, scan, and deploy **final digests**; never treat cache tags as deployment artifacts.

Never pick `mode=max` or `mode=min` out of habit; base the choice on **actual data** inside stages and controlled read/write paths.

## 6. `RUN --mount=type=cache`: Mutable Cache Does Not Equal Image Layer Cache

### 6.1. Cache Mounts in Dockerfiles

BuildKit supports cache mounts when the Dockerfile frontend/builder is compatible. Example:

~~~dockerfile
# This cache path serves Go builds and can be reused across builds.
RUN --mount=type=cache,target=/root/.cache/go-build \
    go build -trimpath -o /out/server ./cmd/server
~~~

Contents under a cache mount can persist across builds depending on builder settings and GC policies. It differs from a final filesystem layer committed to the image: data inside a cache mount is **not automatically committed into final image layers**. Even so, tools inside `RUN` can **read from the cache mount and write results into `/out/server`**; if the cache is manipulated, outputs can still be affected.

### 6.2. Important Options: `id`, `sharing`, `uid`/`gid`, `mode`

Illustrative template:

~~~dockerfile
RUN --mount=type=cache,id=orders-go-cache-v1,target=/root/.cache/go-build,sharing=locked \
    go build -trimpath -o /out/server ./cmd/server
~~~

Common attributes:

| Attribute | General meaning | What to evaluate |
| --- | --- | --- |
| `target` | Path where cache appears in the step | Which tools read/write it, could secrets mix in |
| `id` | Cache region identity for reuse | Unexpected sharing across projects/tenants |
| `sharing=shared` | Allows multiple writers concurrently where backend supports | Whether the tool is safe under concurrent writes |
| `sharing=locked` | Coordinates locking to prevent unsafe concurrent access | Prevents races, **does not** verify integrity |
| `sharing=private` | Allocates a separate cache region on concurrent access | Does not replace cross-job/tenant backend authorization |
| `uid`/`gid`/`mode` | Sets owner/mode when creating cache directory per semantics | Never grant broad write access or sensitive groups |

`sharing=locked` helps tools that do not tolerate concurrent writes to the same cache directory, yet **offers no protection against malicious or stale cache contents**. Scope `id` names by workload/trust tier; never reuse identical IDs casually between untrusted code and releases.

### 6.3. The "Cache Must Be Deletable" Property

Applications and build tools should succeed when cache mounts are empty, garbage-collected, or fail to import. If a build only passes with cache from a specific runner, that indicates an **undeclared dependency**.

Principles:

1. Cache is an optimization, **never the sole source of truth**.
2. Artifacts and dependencies require independent sources, versions/hashes, or signatures per policy.
3. Clean builds (cold builds) must yield equivalent outputs under locked inputs.
4. Warm and cold build outputs should be compared when high assurance is needed.
5. Never store signing keys, kubeconfigs, cloud tokens, or long-lived secrets in cache mounts.

### 6.4. Caution with Package Managers

Tools like pip/npm/Maven/Go maintain their own caches and can check integrity against lockfiles/hashes. However, protection varies. Never assume "the package manager uses checksums, so it cannot be poisoned" if:

- Lockfiles are missing or use broad wildcards/semver ranges.
- Package tarballs/scripts come from untrusted sources.
- Postinstall/build scripts execute code in CI.
- Cache paths are shared across tenants and tools/plugins lack verification.
- A registry provider or signing identity is compromised.

Combine dependency locking, ecosystem-appropriate integrity/signature checks, repository allowlists, cache namespace isolation, and restricted build credentials.

### 6.5. Root vs. Non-Root Permissions with Cache Mounts

A stage might run as `USER 10001:10001` while the cache directory was created owned by root. Builds can fail with `permission denied` despite valid source and Dockerfile. Builders may support `uid`, `gid`, and `mode` on cache mounts to align with the process:

~~~dockerfile
# PATTERN: match stage UID/GID per policy; avoid chmod 0777.
USER 10001:10001
RUN --mount=type=cache,id=orders-pip-10001,target=/home/app/.cache/pip,uid=10001,gid=10001,mode=0750 \
    python -m pip wheel --wheel-dir /tmp/wheels -r requirements.txt
~~~

Prerequisites: `/home/app` and `/tmp/wheels` must be appropriately writable, dependencies/requirements controlled, and the image must include Python/pip. **Do not run verbatim** without base, packages, and lab setup. Fixing cache mount permissions solves DAC errors—it **does not** make the cache trustworthy.

## 7. Secrets, SSH, and Private Data in Build Cache

### 7.1. Why Is Secret Leakage Through Cache Dangerous?

A registry token, cloud key, SSH private key, or `.env` file can end up in images/layers/intermediate artifacts through improper `COPY`, `ARG`, `ENV`, or `RUN` instructions. When exporting cache to a registry/CI service, read permissions may reach wider audiences than those authorized to build or release.

Risk persists even when the final runtime image lacks the secret file. Deleting a secret in a later layer **does not guarantee** earlier contents were purged from cache/layer history.

### 7.2. Anti-Pattern: Copy Credentials Then Delete

~~~dockerfile
# DO NOT DO THIS: illustrates data exposure in layers.
COPY ./deploy-token.txt /tmp/deploy-token.txt
RUN build-tool --token-file /tmp/deploy-token.txt
RUN rm -f /tmp/deploy-token.txt
~~~

These steps can persist the token in layers/intermediate caches, especially when exporting multiple stages or cache records. **Never run this with real tokens.** If it ever happened, treat it as credential exposure: restrict publishing, revoke/rotate, review registry/CI cache retention, and investigate who could read it.

### 7.3. Use BuildKit Secret Mounts

Where supported by the builder/frontend, pass secrets into a `RUN` via dedicated mounts rather than baking them into the image:

~~~dockerfile
# PATTERN: secret provisioned via CI; id must be configured appropriately.
RUN --mount=type=secret,id=repo_token,required=true \
    private-package-tool --credential-file /run/secrets/repo_token
~~~

The snippet illustrates the mechanism; `private-package-tool` is a dummy name. Secret mounts are designed so secrets do not automatically appear in committed layers. **Yet the program inside `RUN` can still copy the secret into output filesystems, print it to logs, or exfiltrate it over the network.** Therefore, trust the executed tools/scripts, restrict token scopes, govern CI egress, and audit.

### 7.4. Secret Contents Do Not Automatically Invalidate Layer Cache

An easily overlooked detail: changing a mounted secret's value generally **does not change a `RUN` instruction's cache key**. If build output depends on the secret value (e.g., a token selects a package set/private repo or license tier), stale cached results may be reused after rotation.

Design builds so outputs do not vary with the secret **beyond access authorization**, pinning dependencies via versions/hashes/artifact digests. When a forced rebuild is intentionally needed, trigger cache invalidation using a **non-sensitive** build arg per policy—never pass the secret itself in `ARG`. Still scan/verify outputs afterward.

### 7.5. SSH Mounts Are Also Access Rights Requiring Limits

`RUN --mount=type=ssh` lets builds use an SSH agent for an operation without copying private keys into layers. Yet it still grants authentication power to whatever servers that agent unlocks. Never expose SSH mounts to untrusted PR/build code or forward agents holding unneeded production rights.

For private modules/dependencies:

- Use read-only credentials narrowly scoped to the exact repository.
- Pin host keys and package origins per policy.
- Never write SSH agent sockets/private keys into cache or logs.
- Never reuse signing/deployment credentials for dependency downloads.
- Revoke tokens/keys when misuse is suspected, even if the final image lacks the secret.

### 7.6. Controlling Data Exported Through Cache

Before enabling external caching for a Dockerfile:

1. Check every `COPY`/`ADD` for secrets, internal source, or credentials entering the builder.
2. Verify `RUN` scripts never print secrets or save `.npmrc`, `pip.conf`, cloud configs, or SSH keys into layers.
3. Evaluate `mode=min`/`mode=max` exposure and cache import sources.
4. Inspect context `.dockerignore`, file permissions, and multi-stage effectiveness.
5. Verify cache backend retention, public/private visibility, IAM, encryption, and auditing.
6. If exposure happens, revoke/rotate secrets and investigate cache copies—do not merely delete the final image.

**Not every cache artifact is sensitive**, yet once a cache can hold intermediate data, classify it at the highest sensitivity level potentially present inside it.

## 8. Six Build Cache Poisoning Risk Scenarios

The scenarios below guide defense and investigation. You cannot conclude a specific builder is vulnerable simply because caching exists. Every case must check **actor capabilities, cache write permissions, and conditions under which the builder reuses content**.

### 8.1. Scenario A — Cache from Untrusted PR Imported by Release Job

**Context:** A team speeds up CI by sharing one cache ref across fork PR builds, main, and releases. PR jobs execute unreviewed code, while release jobs hold keys to sign and push production images.

- **Entry point:** PR code/scripts and the PR job's cache export permissions.
- **Necessary condition:** PR can write to a cache source/scope imported by releases, or alter which cache source releases select.
- **Risk:** Release builders could consume outputs or dependency data created by untrusted jobs when cache-reuse keys align; in severe cases, altering final artifacts.
- **Evidence:** CI workflow effective permissions, cache scopes, cache ref audit, build args, source commits, builder logs, final materials.
- **Controls:** Never feed PR cache into releases; segregate namespaces/credentials by trust tier, sign/scan final images, and retain actual materials.

Do not assume **every** PR can write to main's cache. Many CI providers enforce branch/cache protections; the risk arises **when actual configurations permit** improper read/write paths.

### 8.2. Scenario B — Registry Cache Ref Overwritten

**Context:** Protected releases import `registry.example.test/cache/orders:release`. A credential with push access to the cache repository leaks or is shared broadly across jobs.

- **Entry point:** Registry credential, authorized pusher, or compromised job.
- **Condition:** The cache ref is mutable; a principal outside the release trust tier can replace the object that ref points to.
- **Risk:** The builder imports cache metadata/layers not created by the trusted release pipeline; outputs or availability may be impacted depending on cache selection.
- **Evidence:** Registry push/delete events, before/after digests, principals, cache manifests, and CI logs.
- **Controls:** Separate cache repos from image repos, minimal IAM write permissions, protected references/immutable promotion where appropriate, audits, and build origin verification.

A valid digest on a cache manifest verifies bytes of **the identified object**, not that its publisher was an authorized principal. Unless tooling natively enforces signature checks on cache records, never assume signing the final image solves this gap.

### 8.3. Scenario C — Multi-Tenant Shared Dependency Cache

**Context:** Self-hosted runners serve multiple teams and keep Maven/npm/pip caches in a shared writable directory. Team A's builds trust contents from this cache.

- **Entry point:** Team B's job or a package script with write permissions on the cache path.
- **Condition:** Tooling reads cached items without proper integrity verification, or packages/scripts are unpinned by hash/source.
- **Risk:** Wrong-origin/outdated dependencies, plugins, or binaries get used; also causes availability failures or nondeterminism.
- **Evidence:** Cache filesystem ACLs, UID/GID, dependency locks, hash checks, build logs, artifact outputs, runner sharing.
- **Controls:** Isolate caches per tenant/repo/trust, enforce hashes/lockfiles, prevent untrusted jobs from touching release toolchain caches.

Do not assert all Maven/npm/Go caches are trivially modified and reused: many ecosystems run integrity checks catching hash mismatches. Assess **exact tools and configurations**.

### 8.4. Scenario D — Cache Retains Stale Results

**Context:** A Dockerfile pins a base digest, yet `RUN` installs packages from live repositories. Subsequent builds hit the layer cache even after upstream shipped patches.

- **Entry point:** Not necessarily an attacker; advisory and package source changes outside the cache key.
- **Condition:** The pipeline fails to periodically invalidate cache/rebuild from updated dependency snapshots or re-scan running images.
- **Risk:** Final images keep packages with known fixed CVEs; green build reports foster false confidence.
- **Evidence:** Cache hit logs, SBOMs, package versions, distro advisories, scan timestamps, base digests.
- **Controls:** Scheduled dependency updates, controlled rebuilds, fresh vulnerability scans, and risk-based remediation policies.

**Stale is not malicious**, yet security outcomes can be equally severe if an exploitable CVE remains shipped.

### 8.5. Scenario E — Exporting Intermediate Layers Leaks Source/Secrets

**Context:** A multi-stage builder holds source/private configs. The team enables `mode=max` registry cache and grants pull permissions to all contributors.

- **Entry point:** Read permissions on the cache repository or CI cache service.
- **Condition:** Intermediate layers actually hold sensitive data; the exporter persists them and principals can read them.
- **Risk:** Exposing source code, private package metadata, certificates, or mistakenly baked credentials.
- **Evidence:** Dockerfile/CI cache mode, permitted layer inventories/metadata, registry IAM and audits, secret-handling review.
- **Controls:** Never bake secrets, use secret mounts, narrow exports/visibility, review cache retention, and rotate exposed credentials.

Never treat `mode=min` as a guarantee of "impossible to leak"; check **data written in every layer and the actual cache environment**.

### 8.6. Scenario F — Cache Incompatible Across Platforms and Toolchains

**Context:** A CI wrapper or dependency cache stores native binaries under a key containing only the repo name. `linux/arm64` builds share cache with `linux/amd64` or mismatched compiler versions.

- **Entry point:** Cache key design omitting OS/architecture/compiler/target variant.
- **Condition:** Build tools or wrappers consume cached outputs without checking matching architecture/ABI/hashes.
- **Risk:** Runtime crashes, wrong-platform binaries, nondeterminism, or vulnerabilities from wrong components.
- **Evidence:** Effective CI cache keys, target platforms, toolchain versions, checksums, binary architectures.
- **Controls:** Scope caches by target/toolchain and verify outputs; do not confuse external cache-key bugs with BuildKit's native graph platform handling.

### 8.7. Prioritizing Findings by Trust Boundary

| Finding | Review priority | Reason |
| --- | --- | --- |
| Untrusted PR can write cache sources used by release/signing jobs | **Urgent** | Path from untrusted code to trusted artifacts |
| Release cache registry has long-lived push tokens shared across jobs | **High** | Broad surface to replace objects/cache refs |
| `mode=max` exports internal data to publicly pullable repository | **Urgent** if sensitive data present | Risk of exposing intermediate layers/source/secrets |
| Multi-tenant runners share writable cache mounts and package caches | **High** depending on tools/tenants | Cross-tenant contamination and data read access |
| Stale cache keeps packages with fixed CVEs | **By CVE & exposure** | Runtime risk needing triage and patching |
| Per-job cache contains only hash-verified public dependencies | **Lower conditionally** | Still needs isolation, retention, and final output checks |

These are priority examples, not universal thresholds. Weigh actor privileges, data sensitivity, build permissions, cache reusability, and workload impact.

## 9. Designing Cache Boundaries for PRs, Main, Releases, and Multi-Tenancy

### 9.1. Trust Tiering

Not every build holds the same privileges. One partitioning approach:

| Tier | Executed source | Imported cache | Exported cache | Credentials |
| --- | --- | --- | --- | --- |
| **Fork PR / untrusted** | Potentially unreviewed PR code | Public/sanitized only or PR-specific per policy | PR-only cache; never write release cache | Minimal tokens, no signing/release |
| **Internal feature branch** | In-repo branch, unprotected | Branch/tier-aligned cache | Branch-only cache | No production signing |
| **Protected main** | Reviewed/branch-protected commits | Cache from trusted main or approved sources | Protected main cache | Scoped publishing as needed |
| **Release builder** | Approved source commit/tag | Trusted cache only, or cold build | Protected release cache (if needed) | Signing identity, scoped registry push |
| **Multi-tenant shared runners** | Multiple repos/teams | Never use unpartitioned cross-tenant writable cache | Dedicated namespaces | Isolated IAM, filesystems, daemons |

Columns illustrate **recommended policy models**, not defaults for any specific CI provider. Organizations may intentionally allow PRs to read certain **sanitized read-only public caches** for speed, provided those caches **contain no source/secrets** and importers never treat them as release-trusted outputs.

### 9.2. Tiered Cache Separation Diagram

~~~mermaid
flowchart TD
    PR["PR CI: untrusted code"]
    PC["PR cache: isolated namespace, short TTL"]
    MAIN["Protected main CI"]
    MC["Main cache: protected writers"]
    REL["Release CI: trusted builder"]
    RC["Release cache: protected"]
    SIGN["Sign/attest final image"]
    PR --> PC
    MAIN <--> MC
    REL <--> RC
    MAIN --> REL
    REL --> SIGN
    PC -. "Never import as trusted source" .-> REL
    MC -. "Only when approved by policy" .-> REL
~~~

Separating cache refs only works when **IAM/credentials and builder storage** are also truly separated. If PR jobs hold the same registry push token or global BuildKit daemon write rights as releases, different ref names are not enough.

### 9.3. Designing Keys/Scopes

Factors to consider when scoping cache:

- **Project/repository identity:** prevent repo A from writing cache accidentally imported by repo B.
- **Trust tier:** PR, main, release, or staging carry different privileges.
- **Branch/ref/commit:** which sources can generate cache and under what promotion rules?
- **OS/architecture/target platform:** prevent mixing binaries/toolchains.
- **Builder/frontend version:** cache formats and semantics can differ.
- **Dependency lock checksum:** determines when dependency caches must invalidate.
- **Toolchain/runtime version:** compiler, SDK, and package manager versions.
- **Security epoch:** rotate cache keys/namespaces after incidents or major policy changes.

These attributes partition and govern caches; they do **not** mean concatenating everything into one giant key for every backend. BuildKit computes internal cache keys; CI cache backends have their own keys/scopes. Design to the exact semantics of each layer.

### 9.4. Read-Only Import vs. Export Permissions

An effective improvement is **separating pull-only cache credentials from push cache credentials**:

1. PR jobs may import sanitized caches permitted for reading, if accepted by policy.
2. PR jobs hold **no** credentials to write protected caches.
3. Protected jobs import refs strictly from approved origins.
4. Only trusted builders export/promote caches into protected refs.
5. Registry audits log who changed cache refs/digests; rotate tokens per lifecycle.
6. Signing/deployment identities never enter untrusted build steps.

Cache refs must be permissioned commensurate with the blast radius of jobs **consuming the cache**, not merely the convenience of jobs **producing it**.

### 9.5. Runner Isolation and Docker Sockets

On self-hosted CI, sharing a BuildKit daemon, rootful Docker Engine, or writable workspace creates cross-job bridges. Separating cache repositories is insufficient if PRs can access release daemon state or local caches.

Best practices:

- Use ephemeral/isolated runners per job or tenant when risk is elevated.
- Never mount the host Docker/CRI runtime socket into jobs running untrusted PR code.
- Separate builder services, IAM, and storage state across trust tiers.
- Use rootless mode where fitting to reduce some host privileges—**never** treat rootless as a substitute for IAM/cache isolation.
- Restrict network egress from builders, package registries, and secret mounts.
- Govern permissions to edit CI workflows/configurations and container runtime flags.

**Build cache poisoning and host privileges are distinct risks that compound:** an attacker able to alter caches can escalate further if CI also grants broad runtime sockets or credentials.

## 10. Trusting Cache: Hashes, Signatures, Provenance, and Real Limits

### 10.1. Hashes/Digests Are Not Security Certifications

Cache blobs in OCI/BuildKit ecosystems can be addressed by content digests. When an importer verifies digests against received bytes, it catches **tampering that breaks the hash**. Yet an authorized publisher can still create a **new object with a valid hash**.

Two checks are therefore required:

- **Integrity:** content hash matches the actual object.
- **Authenticity/authorization:** the object/ref was created or promoted by a principal/pipeline trusted by consumer policy.

Without authenticity verification, a SHA-256-intact object may still fall outside the set of **approved inputs**.

### 10.2. Signing the Final Image Does Not Sign the Cache

An image signed with cosign or an equivalent tool asserts that **the final artifact digest** was attested by the signer per trust policy. That signature **does not automatically extend** to intermediate layers/cache records stored under another registry ref, nor prove the builder rejected untrusted caches.

To protect releases:

1. Independently govern trusted cache sources allowed for release builders.
2. Enforce signer/provenance verification on base images and external artifacts.
3. Record actual build materials/source/builder identity in provenance where tooling supports it.
4. Check final digests, SBOM/CVEs, and sign final artifacts **after** gates PASS.
5. If your organization uses dedicated signing/attestation for cache manifests, **enforce verification on the exact cache subject** before import per backend/CI—never assume "cache is signed somewhere" suffices.

Not every cache backend has built-in signature verification; without it, the strongest pattern is **isolation + trusted writers + trusted refs + final verification**, rather than claiming automatic cryptographic signing.

### 10.3. Provenance Must Reflect Actual Materials

An attestation on the final image can capture source commit, builder identity, base digests, and dependency inputs as supported. When investigating cache poisoning, key questions include:

- Which builder produced the artifact and which cache sources was it permitted to import?
- Do actual base/image materials match approved digests?
- Did cache hits cause any verification or test step to be skipped?
- Was signed provenance generated by a trusted builder, or self-reported by an untrusted script?
- Can the final digest be compared against a controlled clean build?

**Do not assume** every provenance schema lists every cache hit/record. If cache-level forensic tracing is required, pipelines may need to store build logs, cache reference digests, CI workflow/run IDs, and registry audits.

### 10.4. SBOM/Scans Must Run on the Final Image

Even when base images and caches are verified, build steps can add dependencies or files via `RUN`, `COPY`, package managers, and generated artifacts. Therefore:

1. Generate/verify SBOMs of the **final image digest**, not just the base.
2. Scan the final digest against a current vulnerability database.
3. Triage CVEs using runtime context, fix availability, vendor advisories, and evidence-backed VEX.
4. Scan secrets/artifact contents per policy; remember not all scanners inspect every intermediate layer or remote cache.
5. Sign/attest the final image after gates PASS, using verified identity/provenance.
6. Re-scan running images when new CVEs/advisories emerge.

**A faster cached build never exempts re-scanning.** Yesterday's scan result reflects yesterday's target and vulnerability database; both databases and policies evolve.

### 10.5. Cold Builds and Independent Rebuilds

Comparing warm builds (importing cache) against cold builds (no cache import, isolated builder) can surface certain cache-induced differences. Yet **do not assume two final image digests will always be identical**, because timestamps, compression, builder versions, platforms, network dependencies, and metadata can prevent bit-for-bit reproducibility.

Requirements:

- Pin source commits, base digests, package locks/snapshots, target platforms, and builder configs.
- Compare functional/content equivalence, SBOMs, configs, and source provenance when byte-level comparison is infeasible.
- Investigate any discrepancy that could impact security; never "disable" checks upon encountering one nondeterministic field.
- Document the **assurance scope**: functional equivalence, package equivalence, or bit-for-bit reproducibility.

### 10.6. How Much Can a Cache Be Trusted?

| Cache source | Appropriate use |
| --- | --- |
| Cache created by protected trusted builder, tight IAM | Can speed up protected builds; still verify final output |
| Public/sanitized cache holding only hash-checked dependencies | May be considered for PR/dev per policy; never treat as release provenance |
| Cache created by untrusted PRs | Confine to matching trust tier; never import into releases |
| Cache with unknown writer or missing inventory | Do not use as trusted source; run clean build and investigate |
| Cache holding exposed sensitive data | Stop sharing, run incident response/rotate secrets; do not reuse until resolved |

## 11. CI/CD: Policy Gates for Cache Sources Before Building

### 11.1. Decision Flow

~~~mermaid
flowchart TD
    S["Source commit + Dockerfile + lockfiles"]
    C["Classify job trust tier and target platform"]
    R["Resolve cache backend/ref and IAM"]
    A{"Cache source approved?"}
    N["Skip cache import / select fresh isolated builder"]
    Y["Import cache from trusted source"]
    B["Build with controlled base digests and deps"]
    M["Record source, cache refs, builder, actual materials"]
    T["Tests + SBOM + CVE + secret checks"]
    P{"Release policy PASS?"}
    X["Block, report, and triage"]
    F["Sign/attest final digest; publish"]
    D["Admission/deploy, runtime monitoring"]
    S --> C --> R --> A
    A -->|No| N --> B
    A -->|Yes| Y --> B
    B --> M --> T --> P
    P -->|No| X
    P -->|Yes| F --> D
~~~

**Disallowed cache does not have to fail the build:** you can **skip cache and run a clean build in a controlled environment**. Conversely, if a pipeline fails without cache from a prohibited source, that is a hidden dependency to fix—not a reason to weaken policy.

### 11.2. Mandatory Pre-Import Gates

| Gate | PASS if | FAIL or unverified |
| --- | --- | --- |
| Trust tier | Cache source is permitted for current job type | PR/untrusted cache declared for release |
| Backend identity | Registry/bucket/service/dir has clear owner | Ref from unapproved endpoint |
| Write permissions | Only authorized principals can export/promote | Untrusted token/runner has write access |
| Read permissions | Does not expose layers/source/secrets outside policy | Private cache shared publicly or cross-tenant |
| Cache scope | Matching repository/branch/platform/toolchain | Shared key/ref causes wrong artifact import |
| Source evidence | Has builder/CI run identity, timestamp, and audit | Unknown creator or last update |
| Storage lifecycle | Clear retention, expiry, revoke/rotate, and delete plan | Indefinite stale cache or no revocation path |
| Builder isolation | Job shares no writable daemon state outside policy | Untrusted job can alter trusted builder's local cache |
| Build output verification | Final image tested/scanned/attested per policy | Pipeline skips verification due to `CACHED` |

A gate missing evidence must never auto-pass. When exceptions are needed, document owner, scope, expiration, and compensating controls; never hand out broad protected cache export permissions to "fix" cache misses.

### 11.3. Policy-Level Pseudocode

This is **illustrative pseudocode**, not directly executable YAML or API calls:

~~~text
INPUT:
    job_type, source_ref, source_commit
    target_platform, builder_identity, requested_cache_sources
    approved_base_digests, dependency_locks

trust_tier = classify_job(job_type, source_ref, protection_rules)
require source_commit is recorded
require builder_identity in approved_builders

for cache_source in requested_cache_sources:
    owner = identify_backend_and_cache_owner(cache_source)
    permissions = obtain_effective_read_write_permissions(cache_source)
    scope = resolve_cache_namespace_branch_platform_toolchain(cache_source)

    if trust_tier == "release":
        require owner in trusted_cache_publishers
        require permissions.exclude_untrusted_writers
        require scope.matches_release_policy
        require source_identity_and_audit_available
    else:
        require cache_source.allowed_for_untrusted_tier

    if source_not_approved:
        skip_import_and_record_reason(cache_source)

build_output = trusted_builder.build(
    approved_base_digests,
    dependency_locks,
    approved_cache_sources_only
)

record build_output.digest, actual_materials, cache_ref_identities
require tests_and_security_checks_pass(build_output)
require final_sbom_and_vulnerability_policy_pass(build_output.digest)

if trust_tier == "release":
    attest_and_sign_final_digest_with_protected_identity()
    publish_final_digest_to_approved_registry()
~~~

Separate **policy decision rights** from scripts executed inside PRs. An actor editing a Dockerfile must never be able to self-declare `trust_tier=release` or `cache_verified=true` to bypass verification.

### 11.4. What Must Be Stored in the Build Record

At minimum:

- Repository/source commit and Dockerfile context/target.
- CI run ID, workflow identity, branch/protection tier.
- Builder/frontend versions and build platform/target platform.
- Base image digests and dependency locks/snapshots.
- Cache sources: backend type, refs, object digests when available, owners, and effective access policies.
- Generated cache exports: destination/mode/scope, writer identity, and retention.
- Final image digest, SBOM, scan timestamp, test results, and provenance/signatures.
- Anomalies/mismatches/exceptions, owners, and release decisions.

Never store registry passwords, private signing keys, SSH agents, access tokens, or secret contents in build records. Retain metadata needed for investigations while respecting internal data classification.

## 12. Dockerfile and CI Examples: Scoped Cache, Still Verifying Outputs

### 12.1. Multi-Stage Go Build Template with Deliberate Cache Mounts

The snippet below illustrates caching for Go modules and Go compiler caches in one build stage. **Image refs/digests are placeholders** requiring policy approval. Cache IDs are named by application and trust tier to signal intent; ID naming is only **one part** of isolation and does not replace IAM or dedicated builders.

~~~dockerfile
# syntax=docker/dockerfile:1
ARG BUILDER_BASE
ARG RUNTIME_BASE

FROM ${BUILDER_BASE} AS build
WORKDIR /src

COPY go.mod go.sum ./
RUN --mount=type=cache,id=orders-go-mod-protected,target=/go/pkg/mod,sharing=locked \
    go mod download

COPY . .
RUN --mount=type=cache,id=orders-go-mod-protected,target=/go/pkg/mod,sharing=locked \
    --mount=type=cache,id=orders-go-build-protected,target=/root/.cache/go-build,sharing=locked \
    CGO_ENABLED=0 go build -trimpath -o /out/orders ./cmd/orders

FROM ${RUNTIME_BASE} AS runtime
WORKDIR /app
COPY --from=build --chown=0:0 /out/orders /app/orders
USER 10001:10001
ENTRYPOINT ["/app/orders"]
~~~

**Conditions for use:**

1. Builder and runtime base images must be resolved, digest-pinned, and verified per origin/trust scope.
2. `go.mod`/`go.sum`, module proxies/checksum databases, and any `replace` directives require review.
3. CI must never let PR jobs share writable cache mount IDs/state with releases.
4. Never mount production credentials/SSH agents into steps running untrusted code.
5. `CGO_ENABLED=0` suits only applications that genuinely support it; test DNS/CA/ABI/platform behavior.
6. Final binaries and file permissions, SBOM/CVEs, provenance, and runtime tests must be verified.
7. Because `type=cache` mounts hold mutable data, **never treat mount IDs or `sharing=locked` as integrity proof**.

If the workflow requires package builder caches to sync across runner instances, explicitly design a compatible backend/mechanism; do not assume BuildKit automatically exports files inside cache mounts via registry `--cache-to`.

### 12.2. Two-Mode CI Pattern: Untrusted PR vs. Protected Release

The shell sample below uses **hypothetical variables supplied by a trusted CI system**. Do not execute without configuration and authorization:

~~~sh
# PR build: NEVER read/write protected release cache and holds no signing keys.
docker buildx build \
  --progress=plain \
  --build-arg BUILDER_BASE="$APPROVED_BUILDER_DIGEST_REF" \
  --build-arg RUNTIME_BASE="$APPROVED_RUNTIME_DIGEST_REF" \
  --tag "orders-api:pr-lab" \
  --load .

# Protected release build: import/export solely protected cache.
# CI must ensure this is a trusted job with appropriately scoped credentials.
docker buildx build \
  --progress=plain \
  --build-arg BUILDER_BASE="$APPROVED_BUILDER_DIGEST_REF" \
  --build-arg RUNTIME_BASE="$APPROVED_RUNTIME_DIGEST_REF" \
  --cache-from type=registry,ref="$PROTECTED_CACHE_REF" \
  --cache-to type=registry,ref="$PROTECTED_CACHE_REF",mode=min \
  --tag "$FINAL_IMAGE_REF" \
  --push .
~~~

This snippet shows only **cache source boundaries**. Using cache refs, build args, and push flags on the CLI is not automatic policy enforcement. Real systems need:

- Identifying protected jobs from trusted branch/tag protection, identities, and approvers.
- Checking registry/cache ref IAM before import/export.
- Producing final SBOMs/scans, verifying actual materials, signing/attesting, and enforcing separate admission.
- Never granting registry push/signing credentials to PR jobs even though the Dockerfile runs.
- Defining fallback behavior on cache backend outages: typically cold builds with full gates rather than relaxing permissions.

**Important:** `mode=min` is chosen to narrow the illustrated export scope; it does not replace secret scanning or intermediate review. If `mode=max` is needed, re-evaluate read scopes and stage data.

### 12.3. Anti-Pattern: One Shared Ref Across All Branches

~~~text
cache_ref = registry.example.test/cache/orders-api:shared

fork PR job:
    --cache-from cache_ref
    --cache-to cache_ref (push permission)

protected release job:
    --cache-from cache_ref
    --cache-to cache_ref (push permission)
    SIGN final image
~~~

If PRs actually hold push access to the exact ref imported by releases, that boundary is broken. Names like `shared` or `latest` provide no special protection; access control and integrity/provenance are what matter.

### 12.4. Selecting Cache Imports by Consumer Privilege

| Consumer | Candidate cache source | What must be proven |
| --- | --- | --- |
| Local developer | Per-machine/dev namespace cache | Contains no production credentials; cannot affect releases |
| Fork PR validation | Per-PR cache or sanitized public read-only cache per policy | Cannot write protected cache; holds no release secrets |
| Protected main CI | Cache produced by protected builders/branches | IAM, refs, builder identity, and audit |
| Release CI | Protected cache only or clean isolated build | Trusted data, protected writers, final security gates |
| Incident rebuild | Clean builder/cold build from approved digests | No reuse of suspect cache; record evidence for comparison |

Priority rule: **the higher the consumer's privileges, the stricter the cache source's provenance and write permissions must be**.

## 13. Practice A — Safely Observing Cache Hits and Invalidation

### 13.1. Objectives

Learners observe:

- Why subsequent builds reuse results from prior runs.
- Changing direct input files generally invalidates dependent steps.
- Changes at an external source **do not guarantee** `RUN` re-executes unless the builder detects a changed input/key.
- Build cache is an optimization, not a security PASS badge.

This lab uses **Docker/Buildx in an authorized isolated environment**—never privileged, never mounting the Docker socket into app containers, using no real secrets, and avoiding public registries outside allowlists. If lacking daemon/builder access, complete the prediction and simulated-output analysis portions.

### 13.2. Two Temporary Lab Files in the Practice Environment

Create **Dockerfile.cache-lab** and **input.txt** in a fresh lab directory provided by your instructor (not inside the current module content files). Example:

~~~dockerfile
# Dockerfile.cache-lab
# Requires an approved base providing /bin/sh, cat, and sha256sum.
ARG BASE_IMAGE
FROM ${BASE_IMAGE}
WORKDIR /work
COPY input.txt /work/input.txt
RUN sha256sum /work/input.txt > /work/result.sha256
CMD ["cat", "/work/result.sha256"]
~~~

~~~text
# input.txt
alpha
~~~

`BASE_IMAGE` must be provided by CI/lab using a verified digest. No networking is needed inside the container; the Dockerfile simply reads a local file and hashes it.

### 13.3. First and Second Builds

In the lab directory (replace placeholder refs before running):

~~~sh
# Real base reference supplied by the instructor/lab.
BASE_REF="registry.example.test/approved/tools@sha256:<DIGEST_DA_XAC_MINH>"

docker buildx build \
  --file Dockerfile.cache-lab \
  --build-arg BASE_IMAGE="$BASE_REF" \
  --tag cache-lab:local \
  --progress=plain \
  --load .

# Rebuild without changing inputs.
docker buildx build \
  --file Dockerfile.cache-lab \
  --build-arg BASE_IMAGE="$BASE_REF" \
  --tag cache-lab:local \
  --progress=plain \
  --load .
~~~

**Expected:** the second build may show `CACHED` on some steps depending on builder state. Exact cache hits depend on BuildKit version, cache state, builder driver, build args, and GC policy. No fixed line count is mandated.

### 13.4. Modifying Input

Next, **inside the lab directory only**, change `input.txt` from `alpha` to `beta` and rerun the build. Per the graph, `COPY input.txt` and the dependent hashing step generally re-evaluate.

Record:

| Run | Input change | What to observe | Security takeaway |
| --- | --- | --- | --- |
| 1 | Fresh lab | Steps execute, cache not yet populated | Output built; no security assurance yet |
| 2 | No changes | `CACHED` may appear | Builder can reuse results by key |
| 3 | `alpha` → `beta` | Steps depending on `COPY`/`RUN` recompute | Input-driven cache invalidation |
| 4 (optional) | Build in a dedicated empty-cache builder | More steps re-execute | Cold build for comparison, not a security scan |

If outputs deviate from expectations, check Dockerfile path, context, builder instance, cache keys, and effective build args. **Never wipe the entire cache of a shared daemon** just to demonstrate a concept.

### 13.5. Reasoning Exercise on Networking

Suppose a Dockerfile has `RUN curl https://example.test/config.json -o /work/config.json`; the upstream file changes, yet Dockerfile/base/source do not. Ask:

1. Does BuildKit necessarily know the URL contents changed?
2. If `RUN` hits cache, is a new network request sent?
3. To verify downloaded contents, how should hashes/versions/sources be locked?
4. When patching is needed, how should dependency versions/snapshots be updated and rebuilt/tested/scanned?

**Answer:** builders do not automatically track changes at remote URLs. Managed sources/versions/hashes, update policies, and output verification are required; never run `curl | sh` from untrusted origins.

## 14. Practice B — Designing a Trust Matrix for External Cache

### 14.1. Hypothetical Scenario

An organization runs three job types:

- `PR-Validation` executes code from pull requests, including unreviewed forks.
- `Main-CI` runs commits past branch protection.
- `Release` holds rights to sign images and push to the production registry.

Currently a single registry cache ref `registry.example.test/cache/orders:shared` is used by all jobs for import/export. The PR registry token has push rights. **This assumption defines the risk scenario**, not the default behavior of any specific CI provider.

### 14.2. Learner Task

Redesign using this table:

| Job | Trust tier | Import cache from? | Export cache to? | Credential scope |
| --- | --- | --- | --- | --- |
| PR-Validation | Untrusted | ... | ... | ... |
| Main-CI | Protected main | ... | ... | ... |
| Release | Protected release | ... | ... | ... |

Requirements:

1. Prevent PRs from writing cache that Releases import as a trusted source.
2. Only Releases hold signing/deployment credentials, per policy.
3. Ref/key names are scoped by repo, tier, and platform.
4. Cache registries/sources have owners, audits, retention, and revocation plans.
5. When cache is lost or suspected poisoned, pipelines have a clean build path from approved inputs.
6. Post-build captures final digest, SBOM/CVE, provenance/signatures, and test results.

### 14.3. Reference Solution

~~~text
PR-Validation:
  import: none or policy-approved sanitized read-only cache
  export: per-PR ephemeral namespace (if genuinely needed)
  tokens: minimal pull scopes, no signing/release

Main-CI:
  import: protected-main cache
  export: protected-main cache, writers restricted to trusted workflows
  tokens: scoped registry/cache tokens; no unneeded prod rights

Release:
  import: protected-release cache or cold build
  export: protected-release cache, approved scope and retention
  tokens: dedicated signing/release identity, never exposed to untrusted RUN
  verify: source, materials, final SBOM/scan, provenance, admission
~~~

If sharing cache from main to release is needed, enforce a **promotion trust policy**; a protected `main` branch does not imply every cache artifact automatically satisfies release requirements. Document who approves and what evidence is needed before import.

### 14.4. Critique Questions

- If the same service account has push access to both PR cache and release cache, are different ref names enough?
- If the CI provider lets fork PRs read protected cache, could that cache hold private source, build secrets, or intermediate layers?
- If release imports `:main-amd64` cache while targeting `linux/arm64`, what needs verification?
- If cache import fails, should scans/attestations be skipped to release on time?
- If a cache record has a valid SHA-256 yet an unauthorized creator, does it satisfy authenticity?

**Guidance:** isolation must live in IAM, builders, cache data scopes, and pipeline policies; hashes do not substitute for trust. When cache is missing or untrusted, clean builds with full gates remain the acceptable choice, even if slower.

## 15. Practice C — Reviewing Intermediate Layers and Secret Handling

### 15.1. Reading a Simulated Dockerfile

~~~dockerfile
# INTENTIONALLY FLAWED PATTERN — do not use with real secrets.
ARG BUILDER_BASE
ARG RUNTIME_BASE

FROM ${BUILDER_BASE} AS build
WORKDIR /src
COPY . .
COPY ./private-config.txt /tmp/private-config.txt
RUN compile-app --config /tmp/private-config.txt -o /out/server
RUN rm /tmp/private-config.txt

FROM ${RUNTIME_BASE} AS final
COPY --from=build /out/server /app/server
USER 10001:10001
ENTRYPOINT ["/app/server"]
~~~

### 15.2. Questions to Answer

1. Can `COPY ./private-config.txt` place the file into layers/intermediate stages?
2. Does deleting the file in a later `RUN` guarantee removing data from older caches/layers?
3. Why is the file's absence from the final runtime image insufficient to prove no leak occurred?
4. If registry cache `mode=max` is used and contributors have pull access, what is the risk scope?
5. Can a secret mount replace this? Where could the tool inside `RUN` still print or copy the secret?
6. If a file holding real credentials was exported, what must be revoked/rotated and which places investigated?

### 15.3. Design Fix

Supply sensitive configs via secret mounts where supported by the builder, strictly in the operation that needs them:

~~~dockerfile
# TEMPLATE: private-config must never be copied into build context layers.
RUN --mount=type=secret,id=build_config,required=true \
    compile-app --config /run/secrets/build_config -o /out/server
~~~

Conditions:

- CI supplies a scoped secret, never a full-access production key.
- `compile-app` does not write the secret into `/out/server`, logs, or cache.
- Build context has `.dockerignore` excluding matching private files.
- Final image and intermediate cache are scanned/checked per policy.
- Tokens/keys are rotated if suspected of ever having been packaged.

**This lab does not require creating real secrets**, pushing cache to registries, or testing by trying to read someone else's sensitive data. Analyzing the Dockerfile, cache permissions, and potentially exported data suffices.

## 16. Monitoring and Investigating Cache Poisoning: What Evidence Is Trustworthy?

### 16.1. A `CACHED` Log Is a Starting Point, Not Conclusive Evidence

Using BuildKit/Buildx with detailed progress output lets operators see which steps were reused, which executed, when caches imported/exported, and related errors. Syntax example:

~~~sh
# Build solely in authorized lab/CI. IMAGE and BASE must be approved refs.
docker buildx build \
  --progress=plain \
  --build-arg BASE_IMAGE="$APPROVED_BASE_REF" \
  --tag "cache-audit:lab" \
  --load .
~~~

**Evidence limits:**

- `CACHED` output states that the builder reused an operation result—**it does not verify integrity or provenance of that record**.
- Depending on BuildKit/frontend/version, progress logs may omit full backend refs/digests and some cache hits.
- Absence of `CACHED` does not prove nothing came from package caches, local workspaces, or external artifacts.
- `--progress=plain` makes logs readable, yet creates no cryptographic provenance or security policy.
- Never dump full build logs publicly; commands and dependency tools can print internal addresses or credentials when misconfigured.

### 16.2. Evidence Sources to Correlate

| Source | Helps answer | Limitations |
| --- | --- | --- |
| CI workflows and job permissions | Who can trigger PR/main/release jobs, who holds tokens? | Git config does not automatically prove effective runtime permissions |
| Buildx/BuildKit logs | Cache imports/exports, operations, errors, observed cache hits | Need not record every cache record or signer |
| Registry audit/manifest history | Who pushed/changed cache ref when, which digest was served? | Some backends omit full history unless auditing is enabled |
| Cache backend IAM | Which principals hold read/write rights on objects/refs? | Displayed permissions may not reflect leaked credentials |
| Builder configuration | Version/driver, cache storage, platform, network policy | Does not prove builder itself was uncompromised |
| Dockerfile/source commit | How were build steps defined? | Effective build args and remote inputs may differ |
| SBOM/scans | Components/CVEs in final image per scanner scope | Misses many intermediate layers or cache events |
| Signed provenance/attestation | Source/materials/builder identity per schema | May not detail cache records/import paths |
| Final image digest | Which final artifact was released? | Does not reveal cache creator without extra logs/provenance |
| Runtime inventory | Which Pods/nodes run which final digest? | Does not reveal build-time cache sources |

### 16.3. Anomalous Signals

Signals warranting investigation, not automatic proof of attack:

1. Release cache ref changes digest **outside protected CI hours** or shows an unknown writer identity.
2. PR workflow suddenly gains push access to a protected cache repository.
3. Cache imports switch from an approved backend to an unfamiliar registry/bucket without a change record.
4. Fork CI jobs export cache to the exact ref consumed by release jobs.
5. Builder suddenly emits a different binary/final SBOM despite seemingly identical source/base/lockfiles.
6. Warm builds show anomalous functional behavior while clean builds from equivalent inputs do not.
7. Image/cache repo permissions flip to public or broader read access.
8. Intermediate cache artifacts show traces of credential files, private configs, or internal data.
9. Rebuilds after an advisory still contain a patched CVE while `RUN` hits stale cache.
10. Multi-platform artifact anomalies or toolchain package caches shared across wrong architectures.
11. CI skips scans/tests because a script claims cache was "already checked last time."
12. Cache backend gets repeatedly wiped/rewritten, forcing fallback to uncontrolled sources.

### 16.4. Classifying Confidence of a Finding

Categorize findings as:

- **Observed:** "Registry audit logged ref `cache/orders:release` changing from digest D1 to D2 at 10:21 by principal P."
- **Correlated:** "Principal P is not on the approved cache writers list; release run R imported D2."
- **Hypothesis:** "D2 may have altered build output." Requires analyzing cache graph, final artifacts, cold builds, and environment.
- **Evidenced conclusion:** only when sufficient data proves outputs/credentials were impacted or a trust violation occurred.

Maintaining these tiers prevents destroying evidence or spreading unsupported accusations.

### 16.5. How Long Should Evidence Be Retained?

Set retention per system sensitivity, compliance requirements, and traceability needs:

- Cache ref/digest history and registry access logs.
- Build job identity, commit, platform, builder version, cache sources, and effective workflow.
- Final image digests, SBOMs, scan/advisory versions, and signatures/attestations.
- IAM change records, token creation/revocation events.
- Incident tickets, approvals, exceptions, and rollout/rollback timestamps.

Never store secret contents in audit logs solely for "completeness"; sensitive logs create secondary incidents. Where evidence sources are limited, explicitly note **insufficient data**.

## 17. Incident Response Runbook for Suspected Cache or Backend Poisoning

### 17.1. Objective

A build cache incident may cause mere performance loss, yet can also lead to **tampered final images, leaked secrets, or false release evidence**. Response must span from the cache source through the builder to the registry and running Pods—never just delete a cache directory and declare it done.

### 17.2. Phase 1 — Identification and Scoping

1. Identify cache backend, ref, digest/object versions, namespace, and suspected timeframe.
2. Identify writer principals, CI jobs, branches/repositories, and authorized tokens.
3. Find builds that imported that cache source, along with source commits, platforms, and final digests.
4. Map final digests to image repositories, deployments, clusters/nodes, and owners.
5. Determine whether build secrets, private source, or intermediate layers were exported.
6. Check whether the cache source is still consumed by protected releases.

If backend audit completeness is uncertain, correlate multiple sources: CI logs, registry events, build records, SBOM/provenance, and deployment inventory. Do not assume every image built from that cache was trojanized; prioritize investigations by blast radius.

### 17.3. Phase 2 — Evidence Preservation and Containment

Before deleting cache:

- Preserve ref/digest mappings, audit logs, workflow versions, build outputs, and metadata within authorized scope.
- Block **new imports/exports** from the suspect source in protected pipelines; fall back to clean builds with full policy checks if needed.
- Revoke push/write rights for suspect principals and invalidate exposed credentials per procedure.
- If secret exposure is indicated, start rotation/revocation and assess what data reached cache readers.
- Log change records and coordinate with SRE/SOC/platform teams to prevent unintended outages.

Never arbitrarily run `docker builder prune`, wipe entire cache backends, delete registry repositories, or restart shared Docker/BuildKit daemons. Those actions destroy evidence and disrupt parallel pipelines; any cleanup must be planned and owner-approved.

### 17.4. Phase 3 — Output Verification and Recovery

1. Select a **clean, isolated, or rebuilt trusted builder**; never import suspect cache.
2. Use verified base digests and approved dependency locks/snapshots.
3. Rebuild high-risk final images; record source/materials and verify outputs per reproducibility criteria.
4. Generate/verify SBOMs, scan CVEs/secrets, and run functional tests on new artifacts.
5. Sign and attest final digests using protected release identities only after policies PASS.
6. Perform canary/rolling updates and match runtime digests; remove or isolate blocked images per rollout strategy.
7. Rotate credentials if suspect code/builds could have reached them; inspect hosts/nodes if other compromise indicators exist.
8. Reconfigure cache namespaces/IAM, purge suspect cache **after preserving evidence**, and verify subsequent builds.

**Note:** `--no-cache` stops the builder from reusing certain layer operation results, yet **does not clear cache mounts, guard against changing dependency registries, or guarantee a clean build environment**. In incidents involving suspected compromised caches/backends/runners, provision fresh builders and lock down all external inputs.

### 17.5. Phase 4 — Preventing Recurrence

- Separate PR/release caches at both IAM and builder storage layers.
- Enforce protected refs or immutable promotion where backends support them.
- Add auditing for import/export sources, signers, and actual materials within tool capabilities.
- Drop `mode=max` exports unless genuinely required; review intermediate data.
- Use secret mounts and scoped credentials; never bake secrets into layers/cache.
- Add cold-build sampling, final-digest SBOM/scans, and advisory-driven re-scans.
- Establish rotation policies for registry/cache credentials and enforce exception expirations.
- Run tabletop drills for unexpected cache ref changes and clean-builder recovery.

### 17.6. When Should a Host/Runner Be Considered Untrusted?

If an untrusted actor gained control of a rootful daemon, modified builder binaries, accessed host paths, or reached signing keys, the issue extends beyond cache poisoning. Broaden the investigation to **CI runners, credentials, image registries, and downstream workloads**, and rebuild runners/hosts per policy.

If only stale cache is found with no signs of a compromised writer/runner, remediate via dependency updates, rebuilds, and scans—no need to assume full host compromise. Match response intensity to evidence.

## 18. Cache Lifecycle Governance: Performance and Security Can Coexist

### 18.1. Cache Is Temporary Data, Yet Unmanaged Access Persists

Caches can outlive multiple pipelines, accumulating obsolete artifacts, misexported sensitive data, or orphaned refs with forgotten owners. Cache governance should define:

- Owners/source approvers and trust tiers.
- Clear naming conventions/cache scopes.
- Mandatory per-environment IAM read/write/delete rules.
- Retention, expiry, eviction/GC, and invalidation handling.
- Cache promotion (if any) from trusted builders, never automatically from arbitrary PRs.
- Audits/alerts on cache ref mutations and permission changes.
- Revocation workflows for incidents, repo ownership transfers, leaked signing keys, or builder trust changes.

### 18.2. Choosing Time-to-Live (TTL) by Data

Short TTLs reduce lingering data and some staleness risks while raising build time/compute cost. Long TTLs boost hit rates while complicating security lifecycles. No single TTL fits every workload.

Illustrative guide:

| Cache | Goal | Policies to consider |
| --- | --- | --- |
| PR ephemeral cache | Speed up repeated pushes on one PR | Short expiry, never shared with releases, no secrets |
| Protected main cache | Improve repeated builds on reviewed code | Protected owners, audits, invalidation on source/lockfile changes |
| Release cache | Cut build times for release artifacts | Strict IAM, provenance, final scanning, planned retention |
| Shared package cache | Reduce package repository load | Pin versions/hashes, isolate tenants and toolchains |
| Intermediate layers holding internal source | Speed up complex builds | Restrict readers, evaluate `mode=max` and DLP |

Tie retention decisions to **what data may be stored**, regulatory constraints, and investigative needs—not build duration alone.

### 18.3. Quality Metrics to Track

| Metric | Why useful | Interpretation limits |
| --- | --- | --- |
| Cache hit ratio | Measures speedup | High hit rate does not prove safety |
| Median/P95 build duration | Tracks performance and cold-build impact | Fast builds might skip crucial gates if policies are flawed |
| % release builds using only approved cache refs | Measures cache origin compliance | Requires defined approved sources and evidence |
| % cache write principals in proper trust tier | Measures backend authorization | Must count effective permissions and potentially exposed tokens |
| % final digests with SBOM/scan/provenance | Tracks release evidence | Content quality can vary |
| Cache ref mutations outside change windows | Drift/incident signal | Not every change is malicious |
| Time to patch CVEs after base/dependency fixes | Measures update agility | Depends on reachability, testing, and SLOs |
| Open/expired cache exceptions | Tracks technical/policy debt | Risk differs per exception |
| Cold rebuild divergence rate vs. expected artifacts | Surfaces nondeterminism or risks | Divergence alone does not prove cache poisoning |

### 18.4. Security Economics

You do not need to ban all caching. A practical approach:

1. Prioritize caches backed by hashes/lockfiles and clear package origins.
2. Segregate environments by trust tier, reserving protected caches for protected releases.
3. Choose `mode=min`/`max` from measured intermediate data and performance needs.
4. Keep cold-build paths ready for cache misses or incidents.
5. Automate digest/dependency updates and final security checks.
6. Monitor build costs, leakage risks, and cache-hit value; tune with real data.

A secure build system should **work when cache is empty**, **run faster with trusted cache**, and **refuse cache that crosses trust boundaries**.

## 19. Common Misconceptions

| Misconception | Reality to understand |
| --- | --- |
| "Cache only speeds things up and cannot affect the product." | Cache can supply outputs/layers/dependencies reused by the builder. |
| "A cache hit means the result was already checked previously." | A cache hit is a reuse decision, not a security attestation. |
| "A matching content digest means the cache is trustworthy." | Digests bind bytes; an untrusted publisher may have written that object. |
| "Registry cache on an internal domain is automatically safe." | Still requires read/write permissions, publisher/CI identity, audits, import policies, and data scoping. |
| "All external BuildKit caches are poisoned." | Imported cache can be safe when origins, permissions, and output verification are sound. |
| "Naming the cache key after the branch is enough." | IAM flaws and workflow/daemon edits can bypass key naming. |
| "PRs and releases sharing a ref is fine because BuildKit hashes content." | If PRs can publish inputs trusted by releases, hashing does not replace authenticity policy. |
| "CI providers always stop PRs from writing main's cache." | Semantics depend on provider, scope, workflow, and effective permissions; always verify. |
| "Signing the final image proves all cache records were signed." | Final artifact signatures differ from cache record signatures/origins, if any exist. |
| "Provenance always records every cache hit." | Many formats record only sources/materials; cache forensics need additional logs/audits. |
| "`--cache-to mode=max` only adds metadata, no sensitive data." | It can export significantly more intermediate results/layers. |
| "`mode=min` can never leak secrets." | Secrets already inside final layers/configs/metadata can still leak. |
| "Deleting a secret in a later `RUN` erases all traces from cache." | Earlier intermediate layers/results can retain prior contents. |
| "`RUN --mount=type=secret` makes every script safe." | Scripts can still copy, print, or exfiltrate secrets. |
| "Rotating a secret automatically invalidates cache." | Secret mount values are generally excluded from cache keys. |
| "`sharing=locked` is an anti-poisoning control." | It serializes concurrent cache access; it verifies neither content nor actor. |
| "Cache mounts always export alongside registry layer caches." | Cache mount storage and lifecycles differ from layer cache; check the backend. |
| "Package manager caches use checksums so lockfiles are unnecessary." | Integrity checks depend on tooling/config; sources, versions, and scripts still need governance. |
| "Passing `--no-cache` guarantees a clean, safe build." | Cache mounts, package caches, workspaces, dependency sources, and builders still matter; no-cache does not scan. |
| "Using `--pull` verifies the image origin." | Pulling can fetch newer mutable images; pin digests and verify publishers/provenance. |
| "Cold and warm caches must yield identical digests everywhere." | Timestamps, toolchains, platforms, metadata, and nondeterminism create differences. |
| "Diverging from a cold build proves an attacker." | Divergence is a signal to investigate, not proof of malicious poisoning. |
| "Cached builds are fast, so we can skip scanning." | Final images still require security gates against current digests and advisories. |
| "Rootless builders solve cache poisoning." | Rootless reduces host privileges; it does not replace cache IAM, trust isolation, or artifact policies. |
| "Deleting suspect cache ends the incident." | Must still audit final images, running Pods, credentials, evidence, and root causes. |
| "Unused cache needs no access control." | Old refs/object copies can retain data or be re-imported later unless revoked/expired. |

## 20. Review Questions with Explanations

**1. What is build cache poisoning?**  
A scenario where an actor intentionally manipulates cache data/records or cache selection rights so a builder reuses unexpected results, potentially affecting outputs or security. Specific permission paths and conditions must be demonstrated; not every cache miss or output delta is an attack.

**2. Are build caches and final image registries the same?**  
No. Build cache stores temporary/intermediate results and metadata for reuse; final images are distributed/deployed artifacts. Cache can reside inside a registry without automatically qualifying as an approved deployable final image.

**3. Why can a cache with a valid SHA-256 still be untrustworthy?**  
Hashes identify content only; anyone authorized to publish objects can create new bytes with a valid digest. You must verify writer identity, authorization, and import policies.

**4. When is an untrusted PR a risk to release cache?**  
When the PR has write rights to cache imported by protected releases, or can alter release workflows/cache sources under reuse conditions affecting build outputs. CI providers may block this via scopes; verify empirically.

**5. Why should import and export permissions be separated?**  
Consumers may be permitted to read sanitized caches while forbidden from writing protected caches. Separating rights stops untrusted jobs from turning cache into release-trusted inputs.

**6. Does `--cache-from type=registry` automatically verify final image signatures?**  
Not by default. Cache import uses backend/builder mechanics; signature/provenance verification must be enforced explicitly by policy, and final outputs still require independent checks.

**7. How does `mode=max` differ from `mode=min`?**  
In supporting exporters, `max` can export more intermediate results than `min`, improving reuse while expanding stored data and potential exposure of source/secrets contained in intermediate layers.

**8. Why can intermediate stages leak data even when the final image lacks the file?**  
Because build results/layers from earlier stages can be exported into cache. Deleting a file in a later layer does not erase older contents from already stored objects.

**9. How does a `type=cache` mount differ from layer cache?**  
A cache mount is a mutable directory exposed inside a `RUN` step for tools to read/write across builds; layer cache is a reusable operation result. Cache mounts do not auto-commit to final layers, yet data read from them can shape `RUN` outputs.

**10. Does `sharing=locked` prove cache integrity?**  
No. It manages concurrent access where supported; data still needs trusted origins, lockfiles, and integrity checks.

**11. Why does changing secret contents not always invalidate cache?**  
Builders generally exclude **secret values** from cache keys to protect confidentiality. If output depends on that value, design builds deterministically and bust cache with non-sensitive inputs when needed.

**12. What if `RUN apt-get update` hits cache after a repository releases a patch?**  
There is no guarantee package indexes refreshed. You need controlled rebuilds against updated dependency sources/versions, final image re-scans, and advisory triage.

**13. Should you run `docker builder prune` on a production CI daemon to handle suspected cache poisoning?**  
Not unilaterally. It can destroy evidence and disrupt other builds; preserve data first, isolate the source, get owner approval, and rebuild in a clean builder when needed.

**14. Why is a CI cache key containing only the repository name insufficient for native compiler outputs?**  
It can mix different platforms, toolchains, versions, or trust tiers. Scope keys accurately and let tools verify outputs instead of trusting folder names alone.

**15. Does `--no-cache` guarantee the entire build uses zero old data?**  
Not completely. Cache mounts, package manager caches, workspaces, external registries, and builder state can still influence results; incident cold rebuilds need fresh builders and locked inputs.

**16. Why are rootless builders insufficient to eliminate poisoned cache risks?**  
Rootless reduces certain host privileges per configuration, yet cached data can still be created/written by untrusted actors or imported improperly by releases.

**17. Cache was wiped and builds fail: should scans be disabled to ship on time?**  
No. Run a clean build in a trusted environment with normal gates; caching is a performance optimization, never grounds to bypass security checks.

**18. When should `mode=max` be used?**  
When intermediate stage reuse is demonstrably needed, the cache backend enforces suitable IAM/retention, and intermediate data has been reviewed as policy-compliant. Never enable by default purely hoping for speed.

**19. Why can a CI signing identity sign an image from wrong inputs even with a valid signature?**  
If CI signs every output without verifying cache/base/dependencies/materials, the signature confirms only who signed the artifact—not that inputs were approved.

**20. What must be recorded to determine whether a cache ref impacted production?**  
Cache sources/refs/digests and writers, CI runs importing the cache, builders/sources/materials, final image digests, registry releases, deployments, and runtime inventories, alongside logs/audits and policies.

**21. How do you distinguish stale cache from malicious poisoning?**  
Stale cache is un-updated old data; poisoning involves intentional manipulation of cache. Conclude malicious intent only with evidence of actor, permission path, and behavior.

**22. Why doesn't a passing cache scan from yesterday replace scanning today's final image?**  
Artifacts/digests/platforms and vulnerability databases may have changed; builds add dependencies; yesterday's scan does not cover today's output.

**23. If a registry mirror cache ref changes digest outside release hours, what should you do?**  
Record the change, identify writers/permissions and importing builds, preserve audits, pause suspect imports, run clean builds, and compare artifacts as needed—without assuming all deployments are compromised.

**24. What matters most if using a sanitized public cache for PRs?**  
Confirm data holds no secrets/private source, ref origins are clear, read permissions fit, PRs cannot alter trusted release refs, and final outputs still pass policy checks.

**25. Why cannot cache serve as the single source of truth for dependencies?**  
Caches can be garbage-collected, stale, wrong-platform, or contaminated; dependencies need verified sources/versions/hashes/signatures and independent build-recovery paths.

## 21. Cache Poisoning and External Cache Control Checklist

### 21.1. Before Enabling External Cache

- [ ] **Identify sources:** registry/local/CI/object storage/inline and supported builder versions/drivers.
- [ ] **Trust boundaries:** which jobs write, which import, which branches/PRs/releases/tenants are involved.
- [ ] **Ownership:** designated owner for cache repositories/namespaces and exception policies.
- [ ] **IAM:** separate read/write/delete rights; never give production push tokens to PRs.
- [ ] **Cache refs:** name/scope by repository, trust tier, target platform, and toolchain requirements.
- [ ] **Input identity:** base images digest-pinned, signers/provenance verified per policy.
- [ ] **Dependencies:** lockfiles, hashes/signatures, package sources, and patch updates governed.
- [ ] **Builder isolation:** PRs cannot write state/cache of trusted builders; avoid infrastructure runtime sockets.
- [ ] **Data classification:** know what source/secret risks intermediate layers/cache mounts could hold.
- [ ] **Exporter mode:** choose `mode=min`/`mode=max` based on real risks and measured benefits.
- [ ] **Retention:** TTL/GC, object versioning if needed, revocation, and investigative retention.
- [ ] **Auditing:** registry/cache backends and CI logs trace down to principal/ref/run.

### 21.2. Inside Dockerfiles and During Builds

- [ ] **Cache invalidation:** understand `COPY`, `RUN`, args, platforms, and external inputs outside cache keys.
- [ ] **Secret mounts:** keep secrets out of `COPY`/`ARG`/`ENV`/layers/logs; `RUN` never copies secrets to outputs.
- [ ] **SSH mounts:** read-only scope to exact sources and withheld from untrusted code.
- [ ] **Cache mounts:** proper `id`/`sharing`/owner/mode; no cross-tenant sharing via backend.
- [ ] **Package caches:** integrity checks, transitive dependencies, and postinstall scripts governed.
- [ ] **Intermediate stages:** review builders/outputs and copied files—not only the final runtime.
- [ ] **Dockerfile frontend/toolchain:** builder versions and origins managed.
- [ ] **External refs:** `--cache-from` accepts only approved sources within the trust tier.
- [ ] **Export destinations:** `--cache-to` prevents untrusted jobs from writing protected refs.
- [ ] **Fallback:** on cache miss/error, cold builds still run with full security gates.

### 21.3. Pre-Release and Post-Deployment

- [ ] **Actual materials:** provenance/build logs verify base images, dependencies, and source/target platforms where supported.
- [ ] **Final digest:** images recorded by digest, not mutable tags alone.
- [ ] **SBOM/CVE:** current final digest scanned, triaged, and exceptions governed by policy.
- [ ] **Tests:** startup/integration/security/smoke tests run on built artifacts, never skipped due to cache hits.
- [ ] **Signatures:** signer identity/issuer/keys verified per policy against the final digest subject.
- [ ] **Admission:** deploy only approved artifacts; never trust cache refs as release images.
- [ ] **Runtime inventory:** map final digests → workloads/clusters for rapid incident response.
- [ ] **Monitoring:** detect unexpected cache writers, ref drift, permission changes, and output anomalies.
- [ ] **Cold rebuilds:** clean-builder path ready, importing no suspect caches and relying on no uncontrolled secrets.
- [ ] **Incident response:** playbook ready to preserve evidence, halt imports/exports, rotate credentials, rebuild, and roll out.
- [ ] **Exceptions:** every exception has scope, owner, expiration, and remediation plan.

### 21.4. Cache Source Inventory Sheet Template

| Field | Value to complete | Status |
| --- | --- | --- |
| Cache backend | Registry/local/CI/object storage and version | Verified / Pending |
| Ref/namespace | Full path and purpose | Verified / Pending |
| Owner | Team, service account, approver | Verified / Pending |
| Data classification | Final/intermediate layers, source/secret risks | Verified / Pending |
| Trusted writers | Principals/CI identities with push/export rights | Verified / Pending |
| Consumers | PR, main, release, repos/tenants | Verified / Pending |
| Trust tier policy | Who may import/export per tier | PASS / FAIL / Pending |
| Platform/toolchain scope | OS/arch/frontend/builder/cache ID | PASS / FAIL / Pending |
| Import evidence | Builder/run/source/cache digests/logs | Verified / Pending |
| Export mode | `min`/`max` or other backend type | Verified / Pending |
| Secret handling | Secret mounts used, layer/config scan, permission review | PASS / FAIL / Pending |
| Final security gates | SBOM/CVE/tests/signatures/provenance/admission | PASS / FAIL / Pending |
| Retention/audit | TTL, owner, revocation, logs, and recovery | PASS / FAIL / Pending |
| Exception/expiry | Scope and end date | None / Yes / Pending |

Never mark "PASS" solely because an image builds or cache hit ratios are high. Outcomes must rest on effective permissions, backend configuration, and timestamped evidence.

## 22. Conclusion and Key Takeaways

**Build cache is both a performance asset and a trust boundary.** Untrusted cache sources can subvert build expectations if actors have write paths and builders reuse affected outputs; uncontrolled cache exports can expose intermediate layers, source code, or secrets; stale caches can retain unpatched dependencies even without an attacker.

The key takeaway is not "disable all caching"—it is **clearly separating where caches are produced, who writes them, who reads them, what data they hold, and how far consumers trust them**. Isolate caches for untrusted PRs, protect main/release caches with IAM and builder isolation, govern `--cache-from`/`--cache-to`, understand `mode=min/max` and `type=cache`, use secret mounts properly, and maintain cold-build workflows for investigations.

In DevSecOps, a build has sound evidence only when the chain **source commit + approved base/dependencies → trusted builder/cache policy → final image digest → SBOM/scan/provenance/signature → deployment/runtime inventory** is verified and traceable. **Cache may shorten execution time, yet must never shortcut the controls that decide whether an artifact is fit for release.**
