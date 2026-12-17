# Distinguishing COPY, ADD, and the Risks of Fetching Remote Content

> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — End-to-end container security across building, distribution, and workload execution: image design, vulnerability scanning, SBOM, registry protection, Linux privilege restriction, secrets, Pod/Kubernetes policies, runtime monitoring, and incident response.  
> **Chapter:** Secure Dockerfiles.  
> **Focus:** Choosing between `COPY` and `ADD`; identifying data sources entering builds; governing tar archives, URLs, Git repositories, checksums, build contexts, and filesystem permissions; mitigating supply-chain risks when fetching remote content.

## 1. Opening Scenario: One Dockerfile Line Changes the Trust Boundary

A team builds an image for `invoice-api`. The Dockerfile contains:

```dockerfile
ADD https://downloads.vendor.example.com/client-latest.tar.gz /opt/client.tar.gz
```

The app just needs a vendor client binary. A reviewer sees HTTPS in the URL and assumes it is safe. Now try answering:

- **Which exact version** is the downloaded file?
- Who can modify the bytes returned by that URL?
- Will the next build definitely receive the exact same bytes as the previous build?
- Is there a checksum verified independently of the server hosting the file?
- Does the file auto-extract, and if so, where do its contents land?
- Do provenance, license, vulnerability, and SBOM records match that client binary?
- If the vendor is compromised, how could the new artifact affect the runtime image?
- Under build caching, will a change at that URL even trigger an immediate re-download?

The issue is not that `ADD` is always wrong or HTTPS is weak. The issue is that **a single Dockerfile instruction can cross the reviewed-source boundary to pull bytes from external systems**. This lesson shows how to turn that operation into a versioned, integrity-verified, traceable workflow.

### Learning Objectives

After this lesson, you can:

1. Distinguish `COPY` and `ADD` semantics across files, directories, tar archives, URLs, and Git.
2. Explain build context, local sources, named contexts, multi-stage `COPY --from`, and how sources affect images.
3. Choose `COPY` by default for local data whenever `ADD`-specific features are unneeded.
4. Distinguish auto-extraction of **local tar archives** from tars fetched via **remote URLs**.
5. Analyze risks of mutable remote content, unpinned checksums, drifting Git branches/tags, redirects, and build caches.
6. Apply `ADD --checksum`, Git commit pinning, and CI fetch/verify workflows where appropriate.
7. Prevent secrets or sensitive files from leaking via build context and Docker layers.
8. Apply `COPY --from`, `--chown`, and `--chmod` in multi-stage Dockerfiles.
9. Design security tests, SBOMs, vulnerability scans, provenance, and registry policies for added sources.
10. Audit a Dockerfile and clearly report which sources are trusted versus unverified.

## 2. Overview: Dockerfiles Do Not Automatically Make Sources Trustworthy

An image combines inputs from multiple origins:

```mermaid
flowchart TB
    SRC["Reviewed source repository"]
    CTX["Build context / .dockerignore"]
    BUILD["Dockerfile + builder"]
    BASE["Base image by tag/digest"]
    REM["Remote URL / Git / package repository"]
    STAGE["Other build stages / external images"]
    ART["Final image layers"]
    SBOM["SBOM, scan, provenance"]
    REG["Registry and Kubernetes"]
    SRC --> CTX --> BUILD
    BASE --> BUILD
    REM -->|"ADD or download step"| BUILD
    STAGE -->|"COPY --from"| BUILD
    BUILD --> ART --> SBOM --> REG
```

Every arrow is a **path introducing bytes into the artifact**. Post-build image scanning still requires governed base sources, dependencies, and binaries; conversely, reviewing the Dockerfile without verifying the final image digest is insufficient.

### 2.1. Five Core Questions When Reviewing Any Copy/Add Instruction

1. **Source:** where does the data come from—local context, stage, image, URL, or Git?
2. **Artifact identity:** is there a specific digest/commit/checksum, or a mutable tag/URL?
3. **Transformation:** is the file copied verbatim, auto-extracted, or executed/unpacked by script?
4. **Destination and permissions:** what path, owner/mode does it receive, and can processes overwrite it?
5. **Lifecycle and evidence:** do the final bytes remain in the image, and have they been scanned/SBOM'd/tested?

Answering these five questions for every critical source establishes the basis for reproducibility and supply-chain risk assessment.

## 3. Comparing `COPY` and `ADD`: Similarities and Differences

Both instructions bring content into the filesystem of the **current build stage**, yet differ in capability.

| Scenario | `COPY` | `ADD` | Recommendation |
|---|---|---|---|
| File from local build context | Yes | Yes | Prefer `COPY` to make intent explicit |
| Directory from local build context | Yes | Yes | Prefer `COPY` |
| Local tar archive | Copies archive file verbatim | Auto-detects and extracts valid tars by default | Choose intentionally: raw archive vs. unpacked contents |
| HTTP(S) URL as direct source | No | Yes | Use `ADD` only with verified source, checksum, and build policy |
| Git repository as direct source | No | Yes on supporting builders | Prefer pinned commit/checkout and provenance |
| Copying from earlier build stage | Yes with `COPY --from` | Not `ADD`'s primary mechanism | Use `COPY --from` |
| Copying from named context/image | Yes with `COPY --from` | No direct equivalent | Verify external source and pin digest |
| Setting Linux owner/mode | Supports `--chown`/`--chmod` | Supported per syntax version | Grant only required permissions |

### 3.1. Basic Syntax

```dockerfile
COPY [OPTIONS] <src> ... <dest>
ADD  [OPTIONS] <src> ... <dest>
```

JSON array forms are also supported, especially helpful when paths contain spaces:

```dockerfile
COPY ["config file.json", "/app/config.json"]
ADD ["vendor bundle.tar.gz", "/opt/vendor/"]
```

A trailing `/` in the destination matters: for a single source file, `/app/config.json` names the target file, whereas `/app/` specifies a target directory keeping the original filename. Pay attention to `WORKDIR` and how relative paths resolve.

### 3.2. Default Selection Rules

- **Copying local files/directories:** use `COPY`.
- **Copying artifacts from a builder:** use `COPY --from=builder`.
- **Extracting a local tar via Dockerfile:** consider `ADD`, after auditing the tar and its contents.
- **Fetching URLs/Git directly:** `ADD` supports this, yet requires verifying provenance, version, and reproducibility; sometimes CI fetch/verify is better.

Never swap `COPY` for `ADD` simply because “add” sounds broader.

## 4. Build Context: `COPY` Cannot Grab Arbitrary Files from the Build Host

**Build context** is the set of files exposed to the builder via the build command's context argument and any declared contexts.

Example:

```bash
docker build -t invoice-api:review .
```

The trailing `.` represents the current directory context. For local context builds, standard source paths in `COPY`/`ADD` resolve relative to that context rather than arbitrary absolute host paths.

### 4.1. What Does This Mechanism Protect?

- Bounds the local file set the Dockerfile can read by design.
- Helps pipelines identify code and build inputs.
- Clarifies the responsibility of `.dockerignore`.

However, build context is **not an absolute security sandbox**: if secrets sit in the context, a malicious Dockerfile or accidental `COPY . .` can pull them into the image. External sources like `ADD URL`, `ADD Git`, or `COPY --from` remain distinct trust boundaries.

### 4.2. Use Narrow Paths Instead of Copying Everything

Unclear example:

```dockerfile
WORKDIR /app
COPY . .
```

It can copy files irrelevant to the app if they reside in the context unignored. Better example:

```dockerfile
WORKDIR /app
COPY package.json package-lock.json ./
COPY src/ ./src/
COPY config/public.json ./config/public.json
```

Paths are illustrative; adapt to real project layouts. Narrow `COPY` makes source reviews clear and typically improves build caching.

## 5. `.dockerignore`: Reducing Unintended Files in Build Context

Docker reads `.dockerignore` at the context root to exclude matching paths from context per supported rules.

Sample template:

```dockerignore
.git
**/node_modules
**/.env
**/.env.*
**/*.pem
**/*.key
**/id_rsa
**/id_ed25519
**/coverage
**/dist
**/tmp
**/*.log
```

This template is illustrative; **do not apply verbatim** if `dist` is a pre-built artifact you genuinely need in the context. Check pattern/path matching and exception ordering under Docker semantics; do not assume complete parity with `.gitignore`.

### 5.1. Risks to Avoid

- Keys and secrets in `.env`, `config/prod.json`, or `.ssh` directories.
- Git history and metadata unnecessary inside images.
- Workspace artifacts, logs, test coverage, and caches.
- Unreproducible developer-machine dependency trees.
- Files holding customer data entering build context.

### 5.2. `.dockerignore` Is Not a Secret Manager

It lowers the chance files enter context, yet cannot prevent:

- Deliberate modification of ignore rules.
- Secrets passed via `ARG` or `ENV`.
- Secrets entering via URL/Git sources or another build stage.
- Builder tools writing secrets to image layers/logs.
- Sensitive files placed at paths outside ignore patterns.

When builds require credentials, prefer **BuildKit secret mounts** or managed CI secret injection. Inspect final artifacts and build caches per policy.

### 5.3. Dockerfile-Specific Ignore

Some workflows support ignore files dedicated to individual Dockerfiles. With multiple Dockerfiles/contexts, verify **the exact ignore ruleset effective for that build command**, rather than reviewing an arbitrary `.dockerignore`.

## 6. `COPY` with Local Files and Directories: Common Pitfalls

Example:

```dockerfile
WORKDIR /app
COPY config/app.yaml ./config/app.yaml
COPY public/ ./public/
```

- `app.yaml` lands at the specified destination path.
- Contents of `public/` copy into the corresponding target directory.
- Source file permissions/metadata can affect destination files per builder semantics.
- Missing context sources normally fail the build.
- Copying multiple sources requires the destination to be a directory ending with `/` per supported syntax.

### 6.1. Do Not Expect `COPY ../secret` to Reach Outside Context

Sources outside the build context are not arbitrary local inputs authors can freely address. Before even examining path normalization details across builder versions, the design rule is **every local source must enter explicitly through the context**.

If an artifact lives in another repository, consider named contexts or dedicated stages rather than widening context to a parent directory containing build-agent secrets.

### 6.2. Copying to Absolute vs. Relative Paths

`COPY settings.json /etc/app/settings.json` uses an absolute target, while `COPY settings.json settings.json` resolves relative to current `WORKDIR`. Placing configs into `/etc` may have runtime permission implications; consider directory creation and `--chown`/`--chmod`.

## 7. `ADD` with Local Tar Archives: Auto-Extraction Is a Key Difference

When the source is a **local tar archive** in a supported format, `ADD` recognizes the archive format and extracts it into the destination by default.

```dockerfile
# Assumes vendor-data.tar.gz exists in local build context.
ADD vendor-data.tar.gz /opt/vendor/
```

Here, the result can be **the files inside the tar** unpacked under `/opt/vendor/`, rather than a single `vendor-data.tar.gz` file.

If you want to **preserve the archive intact**:

```dockerfile
COPY vendor-data.tar.gz /opt/vendor/vendor-data.tar.gz
```

**This distinction matters for security and functionality.** Auto-extraction can create unexpected files, paths, and permissions reviewers did not anticipate.

### 7.1. Archives Are Detected by Content

Builders recognize local tar archives by supported content format rather than `.tar.gz` extension alone. A file named `.tar.gz` with invalid contents may not auto-extract as expected.

### 7.2. Controls Before Using `ADD` on Archives

- Obtain archives from approved sources with checksums/digests.
- List entries, paths, file types, and symlinks prior to building.
- Never trust arbitrary user-uploaded archives as production build inputs.
- Confine extraction destinations to dedicated directories.
- Inspect owners/modes and executable bits post-extraction.
- Avoid copying an entire extracted tree to the final image if only one binary is needed.
- Scan extracted contents, not just the tar filename.

### 7.3. Archive Path Traversal and Symlinks

Malicious archives can contain anomalous entry names, symlinks, or metadata creating extraction hazards in certain tools/contexts. Never assume every extractor behaves identically; inspect archives via updated sandboxes/build tools and avoid unpacking untrusted content with broad privileges.

These steps represent **input risk evaluation**, not an assertion that a specific `ADD` implementation always has traversal bugs.

## 8. `ADD` from HTTP(S) URLs: Downloads Remote Files Without Default Tar Extraction

This is the most commonly misunderstood behavior:

```dockerfile
ADD https://downloads.vendor.example.com/tool.tar.gz /tmp/tool.tar.gz
```

For **remote URLs**, `ADD` downloads the file and writes it to the destination. Under default semantics, tars fetched by URL **do not auto-extract** like local tars.

Comparison:

| Source | Instruction | Default Behavior |
|---|---|---|
| Local tar in context | `ADD tool.tar.gz /opt/tool/` | Can extract valid archives |
| Local tar in context | `COPY tool.tar.gz /opt/tool/tool.tar.gz` | Keeps archive file intact |
| Remote HTTPS tar | `ADD https://example.com/tool.tar.gz /opt/tool.tar.gz` | Downloads archive file, does not extract by default |
| Remote HTTPS file | `ADD https://example.com/config.txt /app/config.txt` | Downloads file and writes destination |
| Remote Git repo | `ADD https://git.example.com/team/repo.git /src/` | Supporting builders can clone repository |

### 8.1. `ADD --unpack` in Newer Builders

Recent Dockerfile frontends support `ADD --unpack=true` to **explicitly** unpack remote tars too. This requires specific Dockerfile syntax/frontend versions (e.g., frontend 1.17+ per Dockerfile reference at the time of writing).

```dockerfile
# syntax=docker/dockerfile:1.17
# Structural example: URL and digest must be replaced with verified artifact.
FROM alpine:3.21
ADD --unpack=true --checksum=sha256:<verified-64-hex> \
    https://downloads.vendor.example.com/tool.tar.gz /opt/tool/
```

Do not run verbatim due to the placeholder checksum. Pin supported frontends, verify checksums, inspect archives, and test extraction behavior. Do not assume this flag works on older pipeline builders.

### 8.2. URL Destinations and Filenames

For files downloaded from URLs:

- Destinations ending in `/` generally derive the filename from the URL path.
- Destinations without a trailing `/` generally specify the full destination file path.
- Specify explicit filenames to avoid surprises with complex URL paths.

Per Dockerfile reference, files fetched via `ADD` from remote URLs default to mode `0600`. For non-root images, explicitly set owners/modes and verify read/execute permissions in the final stage rather than assuming permissions match `COPY` from context. When using `--chmod`/`--chown`, confirm builder support and grant minimal permissions.

Never base security logic on renaming the downloaded filename; **bytes and data provenance** are what must be verified.

## 9. Specific Risks of Remote URLs

### 9.1. Mutable URLs

`https://vendor.example.com/releases/latest/client.bin` can return different contents over time. Even with an unchanged Dockerfile, a subsequent build may receive a different binary.

Risks:

- **Non-reproducible:** cannot prove two builds received identical bytes.
- **Upstream compromise:** server or CDN distributing the binary is compromised.
- **Hard rollback:** unknown which bytes older releases consumed.
- **Scan drift:** one version scanned, another deployed.
- **Network/time dependence:** builds fail during upstream outages.

### 9.2. HTTPS Is Necessary but Insufficient

HTTPS protects transit to an endpoint authenticated via the builder's trust store, yet **does not prove the content is the version approved by your team**. If a publisher/CDN is compromised or replaces the file, HTTPS still delivers the altered bytes cleanly over valid TLS.

### 9.3. Redirects and Network Environment Dependencies

URLs can redirect across CDNs/mirrors. Build policies must govern permitted endpoints, SSL/TLS trust, proxies, and egress. Never grant builders unrestricted Internet access merely to pull an unverified dependency.

### 9.4. “Putting a Version in the Filename” Is Not an Integrity Pin

`tool-v2.4.0.tar.gz` can still be overwritten on the server. Version strings aid traceability, whereas digests/checksums bind bytes; signatures/provenance authenticate publishers when properly verified.

## 10. `ADD --checksum`: Verifying Downloaded Content

Dockerfiles support `ADD --checksum` for compatible remote sources, with different semantics between HTTP and Git.

### 10.1. HTTP(S) Sources

For HTTP, the Dockerfile reference uses SHA-256 formatted as:

```dockerfile
# Placeholder: replace with verified 64-hex-character SHA-256 digest of the artifact.
ADD --checksum=sha256:<verified-64-hex> \
    https://downloads.vendor.example.com/client-v2.4.0.tar.gz \
    /tmp/client.tar.gz
```

If downloaded bytes mismatch the pinned checksum, the build must fail rather than silently accepting the changed artifact. This is a major advantage over unverified URLs.

### 10.2. Where Must Checksums Come From to Be Trustworthy?

It is insufficient to **fetch both the file and checksum from the same potentially compromised server** and treat them as independent evidence.

Prefer:

- Digests recorded in reviewed dependency lockfiles or release inventories.
- Checksums verified via trusted channels or publisher signatures.
- Verified provenance and publisher identities.
- Digest update workflows with code reviewers/change records.
- Matching SBOMs, scans, and artifacts stored in internal repositories.

**SHA-256 proves bytes match an expected hash, not that the source is clean** if an adversary controls the expected value.

### 10.3. Why You Should Not Blindly Update Digests When Pinning Fails

If a build reports a checksum mismatch, investigate upstream changes, redirects, artifacts, or repos. Copying the new hash off a download page just to turn CI green defeats the entire point of pinning.

## 11. `ADD` from Git Repositories: Source Code Is Also a Remote Dependency

Dockerfile `ADD` accepts Git HTTP(S) or SSH URLs on supporting builders. Conceptual example:

```dockerfile
ADD https://github.com/example/approved-library.git /src/approved-library/
```

This is a **remote source**, distinct from `COPY src/ /src/` reading local context. Reviewers must ask:

- Which organization/publisher owns the repository?
- Which branch, tag, or specific commit is selected?
- Does the build rely on a moving default branch?
- Could submodules, scripts, or malicious data enter?
- Does the repo hold private credentials or history unfit for images?
- Is source needed in the **final runtime image** or only in the builder?

### 11.1. Never Rely on Moving Branches

If `ADD` references a default branch, the next build may fetch a different commit despite an unchanged Dockerfile. Tags can also be rewritten on some systems unless immutability policies forbid it.

Prefer specific commit SHAs and publisher/provenance evidence. When using `ADD --checksum` with Git, the checksum corresponds to the commit SHA per Dockerfile reference; use the **full commit SHA** to minimize ambiguity in real policies.

### 11.2. Illustrative Git Pinning Structure

```dockerfile
# Pseudocode: <full-commit-sha> must be replaced with a real verified commit.
ADD --checksum=<full-commit-sha> \
    https://github.com/example/approved-library.git#v2.4.0 \
    /src/approved-library/
```

This uses a tag to document release intent while checking the commit SHA to bind the reference. Check builder versions as Git `ADD` options depend on frontend. Never deploy placeholder snippets directly.

### 11.3. Is `.git` Copied into the Image?

Per BuildKit/Dockerfile reference, when `ADD` pulls from remote Git, the `.git` directory is **omitted by default**; `--keep-git-dir=true` retains it when needed.

Avoid retaining full Git metadata in final runtime images solely to inspect versions. Record commits/digests in controlled labels/provenance instead, keeping history, remote metadata, and internal details out of images.

### 11.4. When Should CI Check Out Instead of Using `ADD Git`?

When the organization requires:

- Commit/tag signature checks and code review.
- Pre-build license/secret scanning.
- Pinning source versions in lockfiles.
- Internal mirrors/private repositories.
- Separating network/credentials from the image builder.
- Provenance tied to source repos and commits.

In such cases, CI checks out verified contents into a narrow build context for `COPY`. This alone does not guarantee safety; CI checkouts and credentials also require protection.

## 12. `COPY --from`: Sources Can Be Stages, Contexts, or Other Images

`COPY --from` differs from standard local `COPY`. It can pull files from a **build stage**, **named context**, or **external image** per builder semantics.

Multi-stage example:

```dockerfile
FROM golang:1.26-bookworm AS builder
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY cmd/ ./cmd/
COPY internal/ ./internal/
RUN CGO_ENABLED=0 go build -o /out/api ./cmd/api

FROM gcr.io/distroless/static-debian12:nonroot AS runtime
COPY --from=builder --chown=65532:65532 /out/api /api
USER 65532:65532
ENTRYPOINT ["/api"]
```

**Significance:** the final stage receives only the executable from the builder, omitting the builder's toolchain, module cache, source, and package manager.

### 12.1. `COPY --from` Can Cross Another Trust Boundary

If `--from` targets an external image or named context, review it like any external dependency. Example:

```dockerfile
# Syntax illustration: image/digest are placeholders, not runnable.
COPY --from=registry.example.com/team/tool@sha256:<verified-digest> \
     /usr/local/bin/tool /usr/local/bin/tool
```

A binary from an external image still needs scanning, publisher verification, provenance, and compatibility checks. `COPY --from` does not make bytes trustworthy merely because they “passed through a stage.”

### 12.2. Never Use `COPY --from=builder / /`

Copying the entire builder filesystem into final can carry:

- Compilers and package managers.
- Build caches and module registry metadata.
- Source code/test fixtures.
- Credentials or build-generated files.
- Binaries unused at runtime.

Copy **only the exact artifacts** and mandatory data files.

## 13. `COPY --chown` and `--chmod`: Minimizing File Permissions at Build Time

For Linux images, Dockerfile options set destination owner and mode:

```dockerfile
COPY --chown=10001:10001 --chmod=0555 \
     build/server /usr/local/bin/server
COPY --chown=10001:10001 --chmod=0444 \
     config/public.json /etc/app/public.json
USER 10001:10001
ENTRYPOINT ["/usr/local/bin/server"]
```

This snippet is illustrative; `build/server`, `config/public.json`, and appropriate target paths must exist.

### 13.1. Why Prefer Numeric IDs?

When minimal images lack full user/group databases, `--chown=10001:10001` avoids resolving `appuser` to UID/GID during build. Apps performing username/home lookups may still need entries at runtime.

### 13.2. Owner/Mode Do Not Replace Runtime Restrictions

Mode `0444` does not make a file universally read-only if a process holds special privileges or resides on another mount. Dockerfile `USER` can be overridden at runtime; Kubernetes `runAsUser`, `capabilities`, seccomp, and read-only rootfs must be verified separately.

### 13.3. Why Not `chmod 777` “Just to Be Safe”?

Opening write permissions globally lets unintended processes alter code, configs, or data. Instead, identify exact writable paths (like `/tmp` or dedicated volumes), apply tight owner/group/modes, and test with the real UID.

## 14. Build Cache: Another Reason Drifting URLs Are Dangerous

Build caches accelerate builds yet create traps for unpinned remote inputs. A pipeline can reuse cached outputs depending on cache keys, frontend, and source handling. Never assume `ADD https://.../latest` **always re-fetches** when upstream updates.

With unpinned remote URLs:

- Cached builds retain stale artifacts.
- Uncached builds pull unexpected newer artifacts.
- Two builders or two runs yield different outputs.
- Incident debugging stalls without source manifests and checksums.

### 14.1. Proper Design

- Pin remote artifacts with checksums/digests or commits.
- Record exact selected artifacts in release metadata.
- Maintain proactive update processes when publishers release new versions.
- Scan/test artifacts **post-build**, bound to the image digest.
- When investigating caches, compare builder configs, cache provenance, and effective inputs.

`--no-cache` does not replace checksums: it simply pulls unverified new bytes.

### 14.2. Limits of Build Reproducibility

Even with fully pinned sources, timestamps, compilers, build flags, package repos, and build environments influence outputs. Target **deterministic inputs, provenance, and artifact verification** first; treat byte-for-byte reproducibility as an added goal where pipelines support it.

## 15. `ADD` vs. `RUN curl/wget`: Which Is Safer?

A common myth is “ban `ADD`, use `RUN curl` instead for safety.” That is **not automatically true**.

| Criterion | `ADD URL` | `RUN curl/wget` |
|---|---|---|
| Network fetch | Builder handles source | Command inside build stage |
| Checksum verification | `--checksum` for HTTP/Git per syntax support | Must implement explicit `sha256sum`/signature checks |
| Authentication | Depends on builder and supported build secrets | Can use secret mounts, avoiding tokens in commands/history |
| Redirect/TLS behavior | Depends on builder | Depends on curl/wget/config |
| Cache semantics | Per builder and source | Per `RUN`/build cache; unaware of remote changes |
| Tooling in stage | No curl needed for simple fetches | Requires curl/wget and shell in stage |
| Processing flexibility | Supported `ADD` flags only | Can chain verify, extract, parse, transform |
| Primary risk | Mutable URL or untrusted checksum | Fetching and executing unverified remote content |

### 15.1. Example `RUN` with Checksum in a Build Stage

```dockerfile
# Structural example only; replace digest/URL before running.
FROM debian:bookworm-slim AS fetch
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*

# Assume EXPECTED_SHA256 comes from reviewed input.
ARG EXPECTED_SHA256
RUN set -eu; \
    curl -fL --proto '=https' \
      https://downloads.vendor.example.com/client-v2.4.0.tar.gz \
      -o /tmp/client.tar.gz; \
    echo "$EXPECTED_SHA256  /tmp/client.tar.gz" | sha256sum -c -
```

**Important:** `ARG` here is strictly for **public checksums**, never tokens/passwords. Committing expected checksums in reviewed source/lockfiles is stronger than allowing callers to pass arbitrary hashes unapproved.

When fetching private packages, use BuildKit secret/SSH mounts or scoped CI identities with log controls. Never embed tokens in URLs like `https://token@host/...`, which leak into history, logs, or telemetry.

### 15.2. When to Choose `ADD`?

A static URL with an approved checksum is where `ADD --checksum` is clean, readable, and auditable. Workflows needing detached signature verification, entry filtering, controlled unpacking, or complex private registry authentication often fit CI fetch/verify or dedicated build stages better.

The deciding factor is **verifiability of the source**, not the instruction name.

## 16. Git and URLs: Preventing Version Drift

For remote inputs, distinguish:

- **Human version:** `v2.4.0`, readable yet not necessarily bound to exact bytes.
- **Git commit SHA:** identifies a specific commit in the Git object model.
- **Archive checksum:** binds bytes to a specific SHA-256.
- **Image digest:** identifies a specific image artifact.
- **Signature/provenance:** authenticates publisher, source, or build process per supported tooling/policy.

### 16.1. Example Control Matrix

| Source | Weak Configuration | Verifiable Configuration |
|---|---|---|
| HTTP binary | `/latest/tool.bin` | Fixed version + approved SHA-256 |
| HTTP tar | Mutable tag URL, unscanned archive | Digest + archive inspection + post-unpack scan |
| Git repo | Default branch or unpinned tag | Full commit SHA + signed release/commit per policy |
| External image | `tool:latest` | Image digest + registry/provenance |
| Build context | Repo-wide `COPY . .` | Narrow context + `.dockerignore` + copy allowlist |
| Dependency install | No lockfile, fetched on startup | Lockfiles/verified packages + controlled build |

### 16.2. Signing Alone Is Insufficient

Signatures prove publisher identity under trust policy, while vulnerability scanning and functional tests address distinct dimensions. A validly signed artifact can still harbor bugs, CVEs, or unwanted dependencies.

## 17. Recommended Workflow: Fetch and Verify Outside the Final Image

For sensitive vendor binaries, a clear workflow is:

1. CI reads a reviewed dependency manifest specifying version, URL, expected checksum or commit, and owner.
2. CI downloads the artifact under controlled network egress.
3. Verify SHA-256/signature/provenance per policy.
4. Check licenses, archive contents, executables, CVEs, and malware policies where available.
5. Stage the verified artifact into a dedicated build context.
6. Dockerfile uses `COPY` to place the verified file into a builder stage.
7. Final stage uses `COPY --from` to copy only the needed runtime binary.
8. Generate SBOM/scan/test the final image; sign, push to registry, and deploy by digest.

```mermaid
flowchart LR
    MAN["Reviewed dependency manifest"]
    FETCH["CI fetch with controlled egress"]
    VERIFY["Checksum/signature + archive scan"]
    CONTEXT["Verified build context"]
    COPY["COPY into builder"]
    FINAL["COPY --from → runtime"]
    QA["SBOM, CVE, tests"]
    REG["Registry → Kubernetes digest"]
    MAN --> FETCH --> VERIFY --> CONTEXT --> COPY --> FINAL --> QA --> REG
```

This is a **preferred option** for critical dependencies, not mandatory for every file in every project. `ADD --checksum` can also satisfy goals if sources/versions are controlled and full provenance is recorded.

### 17.1. Why Internal Mirrors Help

A governed internal artifact registry/mirror helps:

- Retain approved bytes even during upstream outages.
- Reduce builder Internet access.
- Enforce policies and audits on artifact updates.
- Attach SBOMs/scans/signatures per version.
- Reproduce historical builds from stored bytes.

Internal mirrors still need access controls, policy-enforced artifact immutability, and update workflows; if the mirror is compromised, supply-chain risk remains.

## 18. Tar Archives, Unpacking, and Executing New Files

Risk does not stop at downloading exact bytes. An archive or binary from a trusted source can still introduce:

- Executables unused by the application.
- Overly broad file permissions, setuid bits, or mismatched runtime UIDs.
- Symlinks and paths difficult to review.
- Surplus resources copied into the final stage.
- Runtime files spawning unexpected scripts/commands.
- Dependencies with CVEs or incompatible licenses.

### 18.1. Inspect Files Before Copying into Runtime

Inside an authorized builder/staging environment after verifying archive integrity:

```bash
# Inspect metadata only of a trusted archive in test environment.
tar -tf vendor-bundle.tar.gz

# After controlled unpacking:
find /opt/vendor -maxdepth 3 -type f -print
```

Never execute binaries from URLs just to “see if they run” before verifying publisher and integrity. Test runtime behavior inside scoped, least-privilege sandboxes/CI stages.

### 18.2. File Modes and Execution

Executable artifacts need execute permission without allowing app processes to modify code at runtime. Set permissions via `COPY --chmod` or reviewed build steps. Check file ownership and file capabilities if upstream archives include sensitive metadata.

### 18.3. Never Use Container Root to Fix Copy Permission Errors

If a process cannot read a copied file, inspect owner/group, permissions, and `USER`. Never enable `privileged` or host root/`hostPath` to bypass a permission error fixable in the Dockerfile.

## 19. Secrets: Both `COPY` and `ADD` Can Expose Sensitive Data

Dangerous examples:

```dockerfile
COPY .env /app/.env
COPY secrets/private-key.pem /app/private-key.pem
```

If present in context and copied, the file enters an image layer accessible to anyone authorized to pull/inspect the image. **Deleting it in a subsequent layer does not guarantee removing it from earlier layers.**

### 19.1. Other Secret Leak Vectors

- `COPY . .` dragging in local configs.
- Unaudited Git sources containing tokens.
- Dockerfile `ARG TOKEN`/`ENV TOKEN` embedding secrets in metadata/layers/history.
- `RUN curl https://user:pass@...` exposing URLs in logs/history.
- Build tools printing credentials to stdout/stderr.
- Remote archives inadvertently containing secret files.
- Build caches or intermediate images shared across improper boundaries.

### 19.2. Use Build Secrets Only When Truly Required

BuildKit supports secret mounts per build step. Structural example:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS builder
RUN --mount=type=secret,id=repo_token \
    /usr/local/bin/fetch-private-artifact
```

Illustrative snippet only; `fetch-private-artifact` does not exist and requires implementation/review. Secret mounts do not stop a script from writing secrets into image outputs or logs; pipelines must still audit behavior and enforce minimal token scope/TTL.

### 19.3. When Secret Exposure Is Detected

- Assess who could access the registry/artifact/cache.
- Revoke or rotate the credential.
- Remove excess access and determine exposure scope.
- Rebuild cleanly from reviewed inputs, issuing a new digest.
- Audit scans/history and cache retention per policy.
- Log the incident and fix the injection path.

**Never delete the file in a new layer and declare the incident resolved.**

## 20. Copying from External Images: Mind the `--from` Trust Boundary

A common pattern pulls an executable from an external image:

```dockerfile
# Illustrative pseudocode; replace image digest with real verified value.
COPY --from=registry.example.com/tools/helper@sha256:<verified-digest> \
     /bin/helper /usr/local/bin/helper
```

Reviewers must ask:

- Which publisher/registry owns that image?
- Was the digest verified/approved?
- What version is the copied binary, and does it have an SBOM/provenance?
- Do its CPU architecture, libc, and runtime dependencies match the final base?
- What are its license and security patch policies?
- What destination path, mode, and owner does it get?
- Is the binary genuinely needed at runtime?

**Multi-stage separates components; it does not certify sources.** Both external images and internal stages need corresponding verification.

## 21. Decision Flow for `COPY` vs. `ADD`

```mermaid
flowchart TD
    S["Need to bring content into image"]
    T{"Where is the source?"}
    L["Local build context"]
    B["Build stage / named context / image"]
    R["Remote URL/Git"]
    A{"Need default local tar unpack?"}
    C["COPY with narrow paths"]
    U["ADD local tar after archive inspection"]
    F{"Checksum/commit and trust policy exist?"}
    V["ADD --checksum, pin source, and verify"]
    Q["Fetch/verify in CI then COPY"]
    E["Scan + SBOM + test final digest"]
    S --> T
    T -->|"Local"| L --> A
    T -->|"Stage/image"| B --> C
    T -->|"Remote"| R --> F
    A -->|"No"| C
    A -->|"Yes"| U
    F -->|"Yes, builder compatible"| V
    F -->|"Not yet or deep checks needed"| Q
    C --> E
    U --> E
    V --> E
    Q --> E
```

### 21.1. Quick Summary by Use Case

| You Need To... | Prefer First |
|---|---|
| Put local source/code into builder | `COPY` specific paths |
| Move binary from builder to final | `COPY --from=builder` |
| Copy tar file intact | `COPY archive.tar.gz /path/archive.tar.gz` |
| Extract local tar under control | `ADD local.tar.gz /dir/` or reviewed unpack step |
| Fetch immutable HTTPS artifact + checksum | `ADD --checksum` if builder and policy suit |
| Fetch private/complex artifact needing signature checks | CI fetch/verify or build stage with secret mount |
| Fetch reviewed Git source | CI checkout/commit pin or `ADD Git` with commit/checksum |
| Pull tool from external image | `COPY --from` with approved image digest/provenance |

## 22. Practice A — Comparing `COPY` and `ADD` on a Local Tar

> **Environment:** authorized lab/staging build environment. Zero real sensitive data. Describes Dockerfile structure; generate harmless dummy archives via your lab setup.

Suppose context holds `assets-bundle.tar.gz` containing `hello.txt`.

Dockerfile A:

```dockerfile
FROM alpine:3.21
COPY assets-bundle.tar.gz /tmp/assets-bundle.tar.gz
```

Dockerfile B:

```dockerfile
FROM alpine:3.21
ADD assets-bundle.tar.gz /opt/assets/
```

**Questions:**

1. Does Image A contain the archive file or extracted contents?
2. Can Image B create `/opt/assets/hello.txt`?
3. Does renaming the archive file reliably govern unpacking behavior?
4. If the archive's origin is unverified, which option is safe?

**Guided Answers:**

1. A copies the raw archive file.
2. B can extract valid local tars and create corresponding contents.
3. No; builders detect local tars by supported content format.
4. Neither is safe unverified; first verify source, archive entries, checksum, and permissions; `COPY` avoids auto-unpacking but **does not turn a malicious archive safe**.

## 23. Practice B — Detecting and Fixing a Mutable URL

Inspect this Dockerfile snippet:

```dockerfile
FROM alpine:3.21
ADD https://downloads.vendor.example.com/releases/latest/client.bin \
    /usr/local/bin/client
```

### 23.1. Issues

- `latest` does not pin bytes.
- No checksum.
- No publisher/provenance info.
- Unknown whether binary is needed or has suitable execute permissions.
- No testing/scanning of final artifact.
- Build caching can produce inconsistent outputs across environments.

### 23.2. More Controlled Version

```dockerfile
# Placeholder: SHA-256 must come from approved release evidence.
FROM alpine:3.21
ADD --checksum=sha256:<approved-64-hex> \
    https://downloads.vendor.example.com/releases/v2.4.0/client.bin \
    /usr/local/bin/client
RUN chmod 0555 /usr/local/bin/client
```

Verify digest, publisher, binary format, architecture, license, CVEs, and base version. If the final stage needs no shell/package manager, fetch/verify in a builder and copy only the binary into a minimal runtime base.

### 23.3. On Checksum Mismatch

Never silently update the checksum to make CI pass. Record the new bytes/hash in an analysis environment, reconcile against release notices and signatures, verify URL/redirects, and open a change review if upstream updated the artifact.

## 24. Practice C — Git Source and Commit Pinning

A Dockerfile pulls unversioned source:

```dockerfile
ADD https://github.com/example/approved-library.git /src/library/
```

**Findings:**

- Repo can move its default branch.
- No reviewed commit.
- Rebuilds can pull different source.
- Unclear whether source belongs in builder or final stage.

Conceptual revision:

```dockerfile
# Do not run verbatim: replace full-commit-sha with a verified commit.
ADD --checksum=<full-commit-sha> \
    https://github.com/example/approved-library.git#v2.4.0 \
    /src/library/
```

**Acceptance Criteria:**

- Pin full commit SHA or equivalent per builder support.
- Verify publisher/signature per policy.
- Run code/dependency/secret scanning.
- Build inside a builder stage without keeping Git repo/history at runtime unless required.
- Emit provenance and SBOM for the final artifact.

If your organization already checks out signed commits in CI, `COPY` from a controlled context can be even clearer.

## 25. Practice D — Multi-Stage Image with Narrow `COPY`

Suppose a Go project has `go.mod`, `go.sum`, `cmd/api`, and `internal`.

```dockerfile
# Instructional sample; pin digests and verify versions before production use.
FROM golang:1.26-bookworm AS build
WORKDIR /src

# Separate dependency inputs for caching and provenance.
COPY go.mod go.sum ./
RUN go mod download

# Copy only source needed for compilation.
COPY cmd/ ./cmd/
COPY internal/ ./internal/
RUN CGO_ENABLED=0 go build -trimpath -o /out/api ./cmd/api

FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=build --chown=65532:65532 /out/api /api
USER 65532:65532
ENTRYPOINT ["/api"]
```

### 25.1. Why Is This Better Than `ADD . /src`?

- `COPY` explicitly names required local sources.
- Avoids unexpected auto-extraction of local tars.
- Build tools and caches stay in the builder.
- Final stage holds only the executable and base runtime.
- Non-root user and exec-form entrypoint fit shell-less applications.

### 25.2. Mandatory Pre-Release Checks

- Binary starts cleanly in the final stage on target architecture.
- DNS and outbound TLS work if needed; CA trust store verified.
- Graceful shutdown and health endpoint verified.
- No missing data files/configs/libs.
- UID/GID and write/volume permissions verified.
- SBOM/scan and provenance bound to final image.

`CGO_ENABLED=0` is merely an example choice and does not suit every Go project. Never adopt `scratch`/distroless if the app requires unsupplied runtime files.

## 26. Build Secrets and Private Remote Repositories

Real scenario: a build must fetch private source or packages. Common mistake: embedding tokens in the Dockerfile:

```dockerfile
# DO NOT USE: bad example exposing credentials.
ARG PRIVATE_TOKEN
RUN curl "https://$PRIVATE_TOKEN@repo.example.com/package" -o /tmp/package
```

Tokens can appear in build metadata, logs, command history, or monitoring telemetry depending on setup.

### 26.1. Safer Design Direction

- Prefer CI identities with short-lived credentials.
- Use scoped BuildKit secret/SSH mounts without writing tokens into images.
- Restrict egress to approved repositories.
- Verify artifact hashes/signatures after download.
- Never transfer secrets into the final stage.
- Scan image history/layers and audit logs appropriately.
- Rotate credentials if a pipeline leaks tokens.

### 26.2. Using Secrets Does Not Replace Integrity

A private repository can still have packages or tags altered. Valid credentials prove only authorized server access; version/digest/commit pinning and provenance remain essential.

## 27. Dockerfile Linting and Policy as Code

Organizations can automate Dockerfile/CI checks:

| Check Rule | Purpose | Exception Notes |
|---|---|---|
| Warn on `ADD https://...` lacking `--checksum` | Stop unverified mutable remote fetches | Not all frontends support flags identically |
| Warn on `ADD Git` tracking default branch | Enforce commit pinning | Sources may instead be checked out in CI |
| Prefer `COPY` for local files | Clarify intent, avoid accidental auto-unpack | `ADD` on vetted local tars can be valid |
| Warn on `COPY . .` | Curb context/unneeded files | May fit if ignore/tests are strict |
| Block copying secret files | Prevent data leaks | Must check context/layers/logs too |
| Warn on `--from=...:latest` | Avoid mutable external images | Enforce digests/allowlists |
| Warn on root user | Restrict runtime privileges | Some system workloads have approved exceptions |
| Mandate SBOM + final digest scan | Bind results to artifacts | Review scanner coverage |
| Require approved registries/bases | Curb uncontrolled dependencies | Maintain supplier onboarding process |

Never write a naive linter that **bans every `ADD`**, because vetted local tars or checksum-pinned remote sources can be legitimate. Sound policies inspect context and exception justifications.

### 27.1. Block at Admission or CI?

- **CI/build policy:** inspect Dockerfiles, remote sources, checksums, dependency locks, secrets, and build provenance.
- **Registry policy:** restrict push/pull, scanning/signing, artifact immutability.
- **Kubernetes admission:** verify image source/digest/signature and Pod security context.
- **Runtime monitoring:** detect anomalous behavior/credentials/files/network activity.

Kubernetes admission cannot automatically inspect URLs downloaded via Dockerfile `ADD` unless provenance/SBOM captures them. Verify those sources **before publishing the image**.

## 28. When a Remote Source Changes: Investigation and Response

Suppose CI detects a checksum mismatch on `ADD` for a vendor binary. Two main possibilities: legitimate upstream release or unexpected tampering.

Workflow:

1. **Halt publishing** the unverified artifact.
2. Record URL, expected checksum, observed hash, timestamp, builder, and provenance without exposing secrets.
3. Check vendor release channels, signatures/commits, incident advisories, or change records.
4. Identify other builds pulling the same source and which image digests were released.
5. If compromise is indicated, audit registries, builder caches, CI credentials, SBOMs, and deployments using related artifacts.
6. Revoke/rotate credentials if exposure is plausible.
7. Rebuild from verified sources and run functional/security tests.
8. Push the new image with signature/provenance and deploy by digest with rollback and monitoring.
9. Record timeline and tighten policies so mismatches always open reviews rather than auto-updating checksums.

**Never purge caches or swap checksums to silence alerts before preserving evidence.** For running containers, correlate image digests with Pod UIDs, container IDs, nodes, and deploy timestamps.

## 29. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| “`COPY` is always safe.” | It can still copy secrets/malware from context or external images. |
| “`ADD` is always unsafe.” | Valid uses exist: local tars or checksum/provenance-pinned remote sources. |
| “`ADD` always auto-extracts `.tar.gz`.” | Local tars usually extract; remote URL tars do not extract by default. |
| “HTTPS proves an artifact is trustworthy.” | HTTPS protects transport, not content approval. |
| “Tag `v2.4.0` is definitely immutable.” | Tags/URLs can change on some sources; pin checksums/commits. |
| “Having SHA-256 proves the publisher.” | Hashes match bytes to an expected value; the hash source itself must be trusted. |
| “`RUN curl` is safer than `ADD`.” | Both require verifying provenance and integrity. |
| “`COPY --from` from any stage is trustworthy.” | External images/named contexts require separate source/digest checks. |
| “If we don't `COPY` secrets, secrets cannot leak.” | `ARG`/`ENV`, logs, remote sources, and intermediate layers can still leak. |
| “Deleting a file in a later layer cleans the image.” | Earlier layers may retain the bytes. |
| “Build cache guarantees fresh remote files.” | Caches and remote inputs vary across builders and runs. |
| “`.dockerignore` prevents all data leaks.” | It filters context paths per rules; it does not replace secret management. |
| “Signed images cannot contain CVEs.” | Signatures/provenance and vulnerability scanning are distinct controls. |

## 30. Dockerfile Analysis Exercises with Answers

### Exercise 1 — Standard Local File

```dockerfile
COPY config.json /app/config.json
```

**Question:** Should this be changed to `ADD`?  
**Answer:** No. `COPY` is explicit for local files unless a specific justified feature requires otherwise.

### Exercise 2 — Local Tar

```dockerfile
ADD vendor.tar.gz /opt/vendor/
```

**Question:** Main risk when the archive is unreviewed?  
**Answer:** Auto-extraction into the image creating unexpected paths/files/permissions. Requires inventory/checksum/scan plus entry and destination verification.

### Exercise 3 — Remote Tar

```dockerfile
ADD https://downloads.example.com/tool.tar.gz /tmp/tool.tar.gz
```

**Question:** Does it auto-extract?  
**Answer:** Not by default for remote URLs; newer builders support `--unpack` depending on frontend version.

### Exercise 4 — `latest` URL

```dockerfile
ADD https://downloads.example.com/latest/tool /usr/local/bin/tool
```

**Question:** What is missing?  
**Answer:** Version/digest pinning, provenance/owner, byte verification, scanning, and testing. HTTPS does not replace these controls.

### Exercise 5 — Git Source

```dockerfile
ADD https://github.com/example/repo.git /src/
```

**Question:** Is it reproducible by commit?  
**Answer:** No pinning evidence exists on this line; default branches shift. Pin a commit SHA and review source.

### Exercise 6 — Build Stage

```dockerfile
COPY --from=builder /out/api /api
```

**Question:** Advantage over `COPY --from=builder / /`?  
**Answer:** Copies only the needed artifact, excluding builder toolchains/sources/caches from final.

### Exercise 7 — Build Secret

```dockerfile
COPY .env /app/.env
```

**Question:** Is deleting the file in a subsequent `RUN` enough?  
**Answer:** No. Bytes may remain in the earlier layer; remove from image inputs, rotate leaked credentials, and rebuild.

### Exercise 8 — Checksum Mismatch

```text
expected sha256 != downloaded sha256
```

**Question:** Should you update the checksum to match the newly downloaded bytes?  
**Answer:** Not automatically. Investigate release/source/redirects/provenance, approve the new artifact, then update.

### Exercise 9 — Runtime UID

```dockerfile
COPY --chown=10001:10001 app /app
USER 10001:10001
```

**Question:** Does this guarantee the Pod has no host privileges?  
**Answer:** No. Check runtime overrides, capabilities, mounts, seccomp, Kubernetes service accounts, network, and node settings.

### Exercise 10 — Pulling a Tool from an External Image

```dockerfile
COPY --from=vendor/tool:latest /bin/tool /bin/tool
```

**Question:** What is the risk?  
**Answer:** Mutable tag, unpinned provenance/image digest; verify the external image and copied binary.

## 31. Risk Assessment Template for a Remote Source

```text
SOURCE-ID:
Dockerfile / build stage / line:
Instruction: ADD / COPY --from / RUN download / other
Source kind: HTTP(S) / Git / external image / local archive
Upstream publisher / owner:
URL / repo / registry:
Version / branch / tag:
Immutable pin: SHA-256 / Git commit / image digest:
How pin was verified:
Signature / provenance evidence:
Redirects / mirrors:
Build context and network boundary:
Authentication / secret delivery:
Archive entries, file owner and mode:
Destination path and runtime need:
SBOM and vulnerability scan reference:
Artifact final image digest:
Functional and security test result:
Update / rollback owner:
Exception and expiry (if any):
```

A strong audit records more than “OK” next to a Dockerfile line—it captures evidence of **exact selected bytes and why they are authorized**.

## 32. Pre-Merge and Pre-Publish Review Checklist

### Sources and Trust Boundaries

- [ ] Every `COPY` has specific sources within approved contexts/stages/images.
- [ ] `.dockerignore` or narrow contexts exclude sensitive files and surplus data.
- [ ] No unintended `COPY . .`, or thoroughly reviewed.
- [ ] `ADD` on local tars has clear justification, with archive contents/paths inspected.
- [ ] `ADD` on remote URLs has checksums/versions and compliant trust policies.
- [ ] `ADD` on Git pins reviewed commits instead of blindly using default branches.
- [ ] `COPY --from` targeting external images/named contexts uses approved sources and digests.
- [ ] No dependencies rely on `latest` or uncontrolled mutable tags.
- [ ] No unreviewed arbitrary remote script execution during builds.

### Secrets and Filesystem

- [ ] Never `COPY` private keys/tokens/secret configs into images.
- [ ] Never use `ARG`/`ENV` for long-lived secrets.
- [ ] Build credentials use secret mounts or approved mechanisms.
- [ ] Never write secrets into logs, history, artifacts, or caches.
- [ ] Source archives/unpack paths, symlinks, and file modes reviewed.
- [ ] `--chown`/`--chmod` grant minimal permissions matching runtime UID.
- [ ] No leftover compilers/sources/caches copied into final image.

### Final Artifact and Operations

- [ ] Final image digest has SBOM, CVE scan, and passing tests.
- [ ] Provenance/signatures meet organizational policy.
- [ ] Registry permissions restrict push/pull and protect immutable artifacts.
- [ ] Plan exists to bump checksums/commits on upstream releases.
- [ ] TLS, DNS, startup, dynamic libs, filesystem, and health probes tested.
- [ ] Kubernetes Pod securityContext, RBAC/IAM, network, secrets, and node protections checked separately.
- [ ] Rollback capability and telemetry ready to trace deployed artifacts.
- [ ] Owners and justifications documented for any direct remote-source exceptions.

## 33. Official References

Dockerfile capabilities vary across Dockerfile frontend and BuildKit versions. Beyond these examples, consult documentation matching your active builder version:

- **Dockerfile reference (COPY, ADD, --checksum, --unpack, --from):** https://docs.docker.com/reference/dockerfile/
- **Build context and ignore files:** https://docs.docker.com/build/concepts/context/
- **Build secrets:** https://docs.docker.com/build/building/secrets/
- **Build best practices:** https://docs.docker.com/build/building/best-practices/

Examples use placeholder URLs and checksums to avoid suggesting downloading or running unapproved artifacts. Substitute real verified sources/digests, test on your organization's builder, and review before production use.

## 34. Summary: `COPY` Is the Default, `ADD` Is a Purposeful Choice

In secure Dockerfiles, **the provenance of every byte matters just as much as the instruction copying it**.

Remember six points:

1. **`COPY` for local files and build stages:** expresses intent clearly without auto-unpacking local tars.
2. **`ADD` brings extra behaviors:** local tar auto-extraction, remote URL/Git fetches, and frontend-dependent flags like checksum/unpack.
3. **Remote content is a supply-chain dependency:** pin digests/commits, authenticate publishers, control networks, and capture provenance.
4. **Protect build context and secrets:** use `.dockerignore`, source allowlists, secret mounts, and avoid copying private credentials into layers.
5. **Another stage does not automatically mean trusted source:** `COPY --from` still requires vetting stages/images/named contexts, file modes, and runtime dependencies.
6. **Verify the final artifact:** SBOMs, scans, functional tests, image digests, registry policies, and Kubernetes runtime restrictions.

**Core takeaway:** Do not ask “Is `ADD` or `COPY` safer?” as an absolute binary question. Ask **“Where did this data come from, which pinned evidence verified it, how is it transformed, and under what privileges will it run?”** Answering that chain enables DevSecOps teams to design auditable Dockerfiles, build more reproducible images, and curb remote-content risks before artifacts ship and run.
