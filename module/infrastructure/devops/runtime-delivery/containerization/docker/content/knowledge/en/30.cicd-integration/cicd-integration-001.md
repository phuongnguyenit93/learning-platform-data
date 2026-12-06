# Building an Image from a Deterministic Source Version

## 1. Why Does CI/CD Need to Know the Exact Commit an Image Was Built From?

A system may have multiple Git branches, dozens of pull requests, and multiple deployments per day. If a pipeline runs:

```bash
docker build -t team/orders-api:latest .
```

it knows **the name of the image created**, but does not know for certain:

- Which **commit** the actual source code fed into the build belongs to?
- Does the working tree have uncommitted changes or files outside Git?
- Which version of the **base image** and dependencies does the Dockerfile fetch?
- Do two runners select the **same CPU platform** and the same build tools?
- Which **manifest/index digest** does the final image pushed to the registry have?
- Is the deployed artifact the exact image that was tested and approved?

A good CI/CD pipeline does not merely "build successfully". It must establish a verifiable link:

```text
Source repository + exact commit
         ↓ controlled checkout
Build context + Dockerfile + dependencies
         ↓ builder/toolchain + build inputs
OCI image / multi-platform image index
         ↓ push + record actual digest
Registry image@sha256:<digest>
         ↓ provenance verification + release policy
Deployment running the exact tested artifact
```

### 1.1. Learning Objectives

After this lesson, learners can:

1. Distinguish **branch/tag**, **Git commit SHA**, **Git tree**, and **OCI image digest**.
2. Pin the commit checked out by CI and detect an unclean source tree.
3. Control the Docker build context, Dockerfile, base image, and dependencies.
4. Record the commit in OCI image labels without mistaking a label for cryptographic proof.
5. Practice building two images from two Git commits and verifying the difference.
6. Organize a checkout → build → test → push → freeze digest → verify → deploy pipeline.
7. Understand the difference between **traceability** and **bit-for-bit reproducible builds**.
8. Troubleshoot common issues such as floating tags, unexpected cache hits, artifacts not matching the commit, and inconsistent builds across runners.

In the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module, this skill connects Git/CI with Dockerfiles, BuildKit/Buildx, registries, supply-chain security, and deployment via Compose.

## 2. Four Easily Confused Identifiers

| Identifier | Example | What Does It Identify? | Does It Prove Anything on Its Own? |
|---|---|---|---|
| **Git branch** | `main` | A ref name pointing to the current commit | Not fixed; a branch can advance to new commits |
| **Git tag** | `v1.4.2` | A ref name pointing to the tagged commit/object | Can be moved if policy permits |
| **Git commit SHA** | A full hash string from `git rev-parse HEAD` | A specific commit object with metadata and referenced tree | Does not prove the workflow was approved or all build inputs were pinned |
| **OCI image digest** | `registry/team/app@sha256:...` | A content-hashed image manifest or index | Does not by itself prove the source commit or publisher |

### 2.1. A Branch Is a Pointer to Find a Commit, Not an Immutable Snapshot

`main` today may point to commit A, and tomorrow to commit B. If two CI jobs only use:

```bash
git checkout main
docker build -t orders-api:stable .
```

the output can differ even though the pipeline script has not changed. To know exactly what was built from, record `git rev-parse HEAD` **after checkout** and bind the job to the commit requested by the CI event.

### 2.2. Tags Help Name Releases but Still Require Control

A Git tag `v1.4.2` is commonly used for a release; annotated/signed tags can also contain metadata/signatures. However, an organization must still manage permissions to **create, delete, and update tags**, protect the release workflow, and verify signatures/identity when policy requires.

**Do not assume** the name `v1.4.2` always points to the same commit on every remote. When a pipeline builds, resolve the tag to a **full commit SHA** and store both values. Do not use a tag as the sole proof of source provenance.

### 2.3. Commit SHA, Git Tree, and Working Directory Are Not the Same

`git rev-parse HEAD` identifies the current commit. However, `docker build .` by default reads **the contents of the build context directory**, which may contain uncommitted modified files or new files not tracked by Git.

For example:

```text
Commit A:
  app.py has message="hello-A"

Working tree after commit A:
  app.py was modified to message="hello-B" without committing

git rev-parse HEAD -> A
docker build .      -> may package "hello-B"
```

Merely attaching a `revision=A` label to the image **does not prove** the bytes in the image came from A's tree. A clean checkout or a build context generated directly from a verified commit is required.

A Git commit links to a **tree object** describing tracked files with their modes/paths and corresponding blob objects. A build context can include additional inputs **outside Git** if not restricted. This is why both source revision and build context must be controlled.

### 2.4. Image Digest and Git SHA Have Different Roles

```mermaid
flowchart LR
    B["Branch/tag: main, v1.4.2"] --> C["Git commit SHA"]
    C --> T["Git tree / tracked files"]
    T --> X["Docker build context"]
    E["Base image + dependencies + builder"] --> Y["Docker build"]
    X --> Y
    Y --> M["OCI manifest / index digest"]
    C -. "OCI revision label / provenance claim" .-> M
    M --> D["Deploy by repository@sha256:digest"]
```

Two builds from the **same commit** can still produce different image digests if a base image tag drifts, a package manager downloads a newer version, timestamps/file metadata differ, the builder differs, or inputs are not pinned. Conversely, two different commits can produce the **same artifact** when the changes do not affect the build context/runtime output. Therefore, **do not assume a strict one-to-one relationship between commit SHA and image digest**.

## 3. Selecting the Exact Source Version in CI

### 3.1. Capture the Full Commit SHA Instead of Only the Branch Name

Read-only commands:

```bash
git rev-parse HEAD
git rev-parse --verify HEAD^{commit}
git log -1 --format='%H%n%ct%n%s'
git status --short
```

Explanation:

- `git rev-parse HEAD` typically returns the object ID of the currently checked-out commit.
- `HEAD^{commit}` instructs Git to peel the object to a commit when possible; the syntax must be passed properly by the shell.
- `git log -1` helps record the commit ID, commit timestamp, and subject; **commit time is not automatically build time**.
- `git status --short` helps detect local changes; see the exact verification method in the next section.

Printing only `--short` may be convenient for display tags, but it should not replace the **full commit ID** in release metadata. Prefix lengths can be calculated differently across repositories and points in time, and prefixes can collide as a repository grows.

### 3.2. Use the CI Event's Commit, Do Not Re-Fetch the Branch Tip

A pipeline typically receives the **commit SHA associated with its trigger**. For instance, a pull request merge, release tag, or push event each has its own commit source semantics depending on the CI provider.

Safe workflow:

1. CI records the **expected commit** from the approved event/input.
2. Check out that exact commit and ensure the object has been fetched.
3. Verify `git rev-parse HEAD` matches the expected commit.
4. Verify the checkout source belongs to a repository/ref permitted by policy.
5. Use the controlled tree/context for the build.

Do not do this:

```bash
# Anti-pattern: the branch may advance to a new commit while the job is queued.
git fetch origin main
git checkout origin/main
# ... build and label with the old event's commit
```

If CI triggers on commit A but the job checks out `origin/main` at commit B, readers of the logs may mistake B for A when metadata is misrecorded.

### 3.3. Verify a Clean Working Tree

```bash
# Inside the repository checked out in CI.
git status --porcelain --untracked-files=all

# Example guard in a POSIX shell:
test -z "$(git status --porcelain --untracked-files=all)"
```

If `test` returns a non-zero exit code, the working tree has changes detected by `git status`. This is a signal to **stop the release build** and investigate, not ignore.

Limitation: `git status` normally does not list files ignored by `.gitignore`. An ignored file can still be included in the **Docker build context** if `.dockerignore` does not exclude it. Thus a clean worktree **is a necessary but insufficient condition** to assert that all inputs come from Git.

### 3.4. Git Submodules, Git LFS, and Generated Files

A commit may reference a submodule at a specific commit; LFS files have pointers that must be downloaded from storage; code generation may run before `docker build`. If those steps are used:

- Ensure submodule SHAs are pinned and fetched from trusted sources.
- Ensure LFS objects match their pointers/hashes, without silently using missing files.
- Record versions of generators and dependencies.
- Do not allow secrets or local files to "accidentally" enter the output.
- Test checkout/build on a clean runner to detect dependencies on machine state.

Do not blindly use `git clone --depth=1` in every case: a shallow checkout can omit commits, tags, or submodules needed for build metadata or version calculation.

## 4. Docker Build Context: The Actual Input of `docker build`

A command:

```bash
docker build -f Dockerfile -t orders-api:build .
```

has three key points:

1. `-f Dockerfile` selects the **Dockerfile instructions**.
2. The trailing `.` is the **build context**, not an image name or repository.
3. Docker/BuildKit only sees files present in the context according to `.dockerignore` semantics and filters, **not necessarily only committed files**.

### 4.1. `.gitignore` Does Not Replace `.dockerignore`

`.gitignore` tells Git not to track certain files when they have not been added. `.dockerignore` specifies which files/directories are excluded from the Docker build context.

Example `.dockerignore`:

```dockerignore
.git
.env
.env.*
*.pem
*.key
*.log
__pycache__
.pytest_cache
node_modules
dist
.cache
```

This is a suggestion for **one type of application**, not a file to copy verbatim for every project. If `dist` is an actual output that must go into the image or `node_modules` is built by a specific process, design the Dockerfile/context accordingly. `.dockerignore` **helps narrow the context**, and is not by itself a complete secret-checking tool.

A Dockerfile might need `.git` for a version-calculation step, but passing the entire Git history and metadata into the build also carries risks. Usually it is better to **pass verified commit metadata via labels** or use build tooling with appropriate provenance mechanisms, rather than copying `.git` into the runtime image.

### 4.2. Distinguishing a "Clean Commit" from "Clean Build Inputs"

| Check | What Does It Detect? | What Does It Not Prove on Its Own? |
|---|---|---|
| `git rev-parse HEAD` | Checked-out commit | That the build has no external inputs |
| `git status --porcelain` | Tracked/untracked changes not ignored by rules | Whether ignored files are included in the context |
| `.dockerignore` | Rules excluding files from the context | That the remaining files are completely safe/from the right source |
| `docker build --no-cache` | Skips cache reuse within build scope | That dependencies/base image are pinned or output is deterministic |
| Build from verified source snapshot | Reduces inputs outside the snapshot | That dependencies/network/time/toolchain are unchanged |
| Provenance + release verification | Records/verifies builder claims | Does not automatically eliminate all code vulnerabilities |

### 4.3. Does Building from a Git Remote Pin the Source?

BuildKit supports certain forms of **Git build context** from a repository/revision (syntax and commit-pinning capabilities vary by Buildx/BuildKit version). Using a mutable ref URL such as `#main` can still fetch different trees at different times. When relying on a Git context:

- Pin the **full commit checksum** using syntax supported by the current builder.
- Verify repository and commit reachability/authorization according to CI policy.
- Check whether the builder fetches the source from the remote itself, as the builder's network and credentials may differ from the CLI's.
- Do not assume a URL with a tag name but no checksum is an immutable source.

The lab in this lesson uses a **local build context after checking out a specific commit**, which is easy to observe and does not depend on the Git context syntax of a particular Buildx version.

## 5. From Source Commit to Image: Inputs That Must Be Locked

Reproducibility cannot be guaranteed solely by `git checkout <sha>`. A Docker build takes many other inputs:

| Input | Risk When Left Unpinned | How to Control |
|---|---|---|
| Git source | Branch/tag changes | Check out full commit and enforce protected ref policy |
| Dockerfile/context | Files outside Git, wrong context directory | Minimal context, `.dockerignore`, worktree checks |
| Base image | `python:3.13-alpine` can point to a new image | Pin `FROM ...@sha256:<actual-digest>` |
| Package dependencies | Unversioned `pip install package` or missing lockfile | Lockfile with ecosystem hashes/checksums; trusted private mirror |
| Toolchain/BuildKit | Compiler/build tool version changes | Reviewed builder version, runner image, and upgrade process |
| OS/platform | amd64 vs arm64 produces different output | `--platform`, per-architecture testing, and index digest |
| Environment/ARG | Environment variables alter behavior | Specify necessary public build configuration and record metadata |
| Time, locale, ordering | Timestamps and build order alter output | Normalization, `SOURCE_DATE_EPOCH` when supported by toolchain |
| Remote downloads | URL returns new bytes or download is replaced | Checksum/signature, immutable artifact store |
| Cache | Uses stale result when inputs are not accurately declared | Model build dependency graphs properly, test in clean environment |
| Secrets | Build ARG leaks secret, image layers retain credentials | BuildKit secret mounts, secret scanner, never COPY secrets |

### 5.1. Pin the Base Image by Digest

```dockerfile
# TEMPLATE: replace the digest with an actual value verified via the registry.
FROM python:3.13-alpine@sha256:<ACTUAL_64_HEX_DIGEST>
```

Here `sha256` identifies a **manifest or image index** by content hash. A multi-platform index can contain separate manifests for `linux/amd64` and `linux/arm64`; the same index digest does not mean identical binary bytes across every platform.

Do not invent a 64-character digest just so the Dockerfile parses. Retrieve the real digest from the registry, verify the publisher, submit it for review, and update it in a controlled manner when patches arrive. **Pinning does not mean forgetting** the base image.

### 5.2. Lock Dependencies and Build-Time State

`RUN apk add curl`, `RUN apt-get update && apt-get install`, `RUN pip install requests`, or commands downloading the "latest" artifact can yield different outputs across builds even when the Git commit stays unchanged.

For example:

```dockerfile
# Illustrates the risk; DO NOT use for releases requiring reproducibility:
RUN pip install some-library
```

A better approach is to use a lockfile generated/reviewed according to the package manager, verify checksums where supported, and specify the dependency registry/mirror. Pinning version numbers alone **may still be insufficient** if an artifact is republished or a build script fetches external data.

### 5.3. Three Different Levels of Commitment

1. **Source traceability:** knowing which commit an image is *claimed* to be built from, backed by CI evidence and build metadata.
2. **Controlled rebuild:** controlling enough inputs so someone else can rebuild an image with **equivalent expected behavior**.
3. **Bit-for-bit reproducibility:** identical deterministic inputs producing **identical bytes/artifact digests** when rerun under defined conditions.

Level 3 is much harder due to timestamps, compression, environment, metadata, and toolchain differences. Two images having different digests **does not by itself prove the code differs**, and two images having the same digest **does not prove the publisher is safe**. Interpret results according to goals and policy.

## 6. Lab A — Create a Repository with Commit A and Its Corresponding Image

This self-contained lab lets learners demonstrate: **a source commit is checked out, an image is built from that source, and the revision is recorded in image metadata**.

Prerequisites:

- Git, Docker Engine running Linux containers, permission to pull `python:3.13-alpine` if not already cached locally.
- Run on a learning machine/Engine; **do not use image names that collide with other workloads**.
- Use a POSIX shell (Linux/macOS/Git Bash/WSL). PowerShell has different variable and heredoc syntax.
- No private registry, cloud account, public network service, or database required.
- The lab only creates a temporary repository and local images; it does not push or delete anyone else's data.

### 6.1. Prepare the Directory and Three Files

```text
source-image-lab/
├── .dockerignore
├── Dockerfile
└── app.py
```

`app.py` at version A:

```python
print("hello-from-commit-A")
```

`Dockerfile`:

```dockerfile
FROM python:3.13-alpine

ARG SOURCE_COMMIT=unknown
LABEL org.opencontainers.image.title="source-image-lab"
LABEL org.opencontainers.image.revision="$SOURCE_COMMIT"

WORKDIR /app
COPY app.py /app/app.py

# Non-root numeric UID; script only reads file and prints to stdout.
USER 10001:10001
CMD ["python", "-u", "/app/app.py"]
```

`.dockerignore`:

```dockerignore
.git
.env
.env.*
*.pem
*.key
__pycache__
```

In `Dockerfile`, `SOURCE_COMMIT` is a build argument **used to record metadata**, not proof that Git was checked out properly. It can be passed incorrectly or deliberately spoofed. CI must verify the value against Git and enforce provenance/trust policy if origin guarantees are required.

The tag `python:3.13-alpine` keeps the lab simple, but is a **mutable base image reference**. This lab demonstrates source traceability and **does not guarantee bit-for-bit reproducibility**. For production, pin a real base digest and manage update cycles.

### 6.2. Initialize Git and Create Commit A

In the `source-image-lab` directory:

```bash
git init -b main
git add app.py Dockerfile .dockerignore
git -c user.name="Docker Lab" \
    -c user.email="lab@example.invalid" \
    commit -m "lab: source A"

REV_A=$(git rev-parse HEAD)
SHORT_A=$(git rev-parse --short=12 HEAD)
printf 'Revision A: %s\n' "$REV_A"
git status --porcelain --untracked-files=all
```

`git init -b main` requires a Git version supporting initial branch naming. On older Git versions, initialize the repository accordingly and set the branch name using the supported method.

The commit ID is a **real value generated by Git**, different for each repository/practice run. Do not copy an illustrative SHA from this article. `git status` should report no uncommitted tracked or untracked files here.

### 6.3. Build Image A from a Clean Tree

```bash
# POSIX shell; guard must pass before continuing.
test -z "$(git status --porcelain --untracked-files=all)"

docker build \
  --build-arg SOURCE_COMMIT="$REV_A" \
  -t "source-image-lab:$SHORT_A" \
  .
```

Because `Dockerfile` uses `COPY app.py /app/app.py` and the context is `.`, runtime code comes from `app.py` in this directory. In the lab, that file is already committed and unmodified. On a production runner, combine this guard with controls for ignored files, dependencies, and the build environment.

### 6.4. Verify Behavior and Image Label

```bash
docker run --rm --network none "source-image-lab:$SHORT_A"

docker image inspect "source-image-lab:$SHORT_A" \
  --format 'ImageID={{.Id}} Revision={{index .Config.Labels "org.opencontainers.image.revision"}}'
```

Expected:

```text
hello-from-commit-A
Revision=<full Git commit SHA A>
```

`--network none` shows that the demo app needs no network to run. This is not appropriate for every real API/worker; configure networking based on requirements and threat model.

**Important:** `docker image inspect .Id` is typically the local image config digest, not necessarily equal to the **registry manifest/index digest** that CI records after `--push`. The revision label is only builder-written metadata, **not a signature or identity guarantee**.

## 7. Lab B — Create Commit B, Build Another Image, and Compare A/B

### 7.1. Make an Intentional Source Code Change Only

Update `app.py` to:

```python
print("hello-from-commit-B")
```

Then:

```bash
git diff -- app.py
git add app.py
git -c user.name="Docker Lab" \
    -c user.email="lab@example.invalid" \
    commit -m "lab: source B"

REV_B=$(git rev-parse HEAD)
SHORT_B=$(git rev-parse --short=12 HEAD)
printf 'Revision B: %s\n' "$REV_B"
test "$REV_A" != "$REV_B"
```

The `test` command confirms the new commit differs from commit A; if it fails, inspect the repository and commit step—do not attach image tag B to uncommitted code.

### 7.2. Build B and Verify Output

```bash
test -z "$(git status --porcelain --untracked-files=all)"

docker build \
  --build-arg SOURCE_COMMIT="$REV_B" \
  -t "source-image-lab:$SHORT_B" \
  .

docker run --rm --network none "source-image-lab:$SHORT_B"

docker image inspect "source-image-lab:$SHORT_B" \
  --format 'ImageID={{.Id}} Revision={{index .Config.Labels "org.opencontainers.image.revision"}}'
```

Expected output: `hello-from-commit-B` and revision label equal to `REV_B`.

### 7.3. Compare Both Images Side by Side

```bash
printf 'A: %s\nB: %s\n' "$REV_A" "$REV_B"

docker run --rm --network none "source-image-lab:$SHORT_A"
docker run --rm --network none "source-image-lab:$SHORT_B"

docker image ls --filter reference='source-image-lab:*'
```

| Local Image | Source in Lab | Expected Behavior |
|---|---|---|
| `source-image-lab:$SHORT_A` | Commit A | Prints `hello-from-commit-A` |
| `source-image-lab:$SHORT_B` | Commit B | Prints `hello-from-commit-B` |

The two image names correspond to **two different committed source states**. Still, tag names remain local aliases that can be retagged. For production deployments, lock the image digest after push and bind the digest to the commit in the release record instead of relying on tags alone.

### 7.4. Return to Exact Commit A to Rebuild

Run on the lab repository only when the working tree is clean:

```bash
git switch --detach "$REV_A"
test "$(git rev-parse HEAD)" = "$REV_A"
test -z "$(git status --porcelain --untracked-files=all)"

docker build \
  --build-arg SOURCE_COMMIT="$REV_A" \
  -t "source-image-lab:rebuild-A" \
  .

docker run --rm --network none source-image-lab:rebuild-A
git switch main
```

Expected behavior remains `hello-from-commit-A`. **Do not claim the image ID/digest must be 100% identical** merely because commit A was checked out: the base image tag and build metadata may have changed between builds. Testing bit-for-bit reproducibility requires controlling all inputs from Section 5.

`git switch main` returns the working tree to the main branch; shell variables `REV_A` and `REV_B` only persist in the current terminal. If the terminal is closed, you can retrieve the commits with `git log`.

### 7.5. Do Not Delete Resources Outside Lab Scope

If you want to clean up only the lab image tags, do so only after confirming no other containers are using those images:

```bash
docker image ls --filter reference='source-image-lab:*'

# Only when the three tags belong to the lab and are no longer needed for testing:
# docker image rm "source-image-lab:$SHORT_A"
# docker image rm "source-image-lab:$SHORT_B"
# docker image rm source-image-lab:rebuild-A
```

Do not run `docker system prune -a` or `docker image prune -a` just to clean up an exercise: they have broad scope and can delete caches/images belonging to other work.

## 8. Lab C — Why a Commit Label Alone Does Not Guarantee Provenance

Suppose someone intentionally passes the wrong variable:

```bash
# Illustrates the RISK only; do not use an image created this way for release.
# Working tree is currently at main/commit B after Lab B.
docker build \
  --build-arg SOURCE_COMMIT="$REV_A" \
  -t source-image-lab:mislabelled \
  .
```

In this case, the Docker build context contains code B while the label claims the source is commit A. Because `SOURCE_COMMIT` is just a string supplied to the Dockerfile, **it is not automatically cross-checked against Git**.

To observe the mismatch:

```bash
docker run --rm --network none source-image-lab:mislabelled
docker image inspect source-image-lab:mislabelled \
  --format 'Revision={{index .Config.Labels "org.opencontainers.image.revision"}}'
```

An output like:

```text
hello-from-commit-B
Revision=<SHA-A>
```

proves that **a forged or inaccurate label can easily exist**. OCI labels are useful for tracing/debugging, but trustworthiness requires:

- Protected CI that checks out the **exact event SHA**.
- Working tree/context guards and source policy.
- Provenance attestations binding the subject to the image digest, builder, and source commit.
- Verifying identity/signature/provenance against a trust policy.
- Comparing the deployed artifact against the approved release digest.

Do not push the mislabelled image to a production registry. If cleaning up, remove only the lab's specific tag when safe.

## 9. From Local Lab to CI: What Must a Pipeline Pin?

```mermaid
flowchart TD
    A["CI event: expected commit SHA"] --> B["Check out exact commit"]
    B --> C{"HEAD matches and worktree clean?"}
    C -->|"No"| X["Fail pipeline"]
    C -->|"Yes"| D["Controlled Docker build context"]
    D --> E["Pin base image / dependency inputs"]
    E --> F["Buildx build + tests"]
    F --> G{"Tests/security gate pass?"}
    G -->|"No"| X
    G -->|"Yes"| H["Push image once to registry"]
    H --> I["Capture OCI digest after push"]
    I --> J["Verify provenance/signature per policy"]
    J --> K{"Commit, subject digest, builder valid?"}
    K -->|"No"| X
    K -->|"Yes"| L["Deploy repository@sha256:digest"]
    L --> M["Smoke test and save release evidence"]
```

### 9.1. The Source SHA Must Come from a Trusted Event

CI providers typically expose a variable for the commit being built, but its semantics can differ across push, pull request, merge queue, and tag release events. For example, a PR job might check out a **synthetic merge commit** rather than the contributor's head commit. Explicitly define **which artifact is approved**.

Principles:

- Push/release job: use the SHA of the approved commit/ref.
- PR test: run untrusted code in a sandbox; **do not grant production push permissions or production signing identity**.
- Tag release: resolve the tag to a commit, and check ref protection/signatures when policy requires.
- Merge queue: know whether the tested commit is the merge result or branch head, and avoid recording inaccurate provenance.

A pipeline must not use the same registry push token for all untrusted PR events.

### 9.2. Build, Test, and Deploy Must Reference the Same Artifact

Common anti-pattern:

```text
CI A: build source commit X → test image:latest
CI B: checkout branch main (now commit Y) → build image:latest
Deploy: pull image:latest (might be Z)
```

This makes "tested" fail to prove that the running image is the tested image.

Good design:

```text
Source commit X
   ↓
Build/push artifact digest D
   ↓
Pull/test exact digest D
   ↓
Approve release digest D
   ↓
Deploy exact digest D
```

If an image must be tested before push, run tests in the builder/local store and then publish **that exact artifact** as supported by the system. If another step **rebuilds from source**, treat the output as a new artifact and verify its digest/tests accordingly; do not assume two builds are always bit-identical.

### 9.3. Human-Readable Versions and Content Identity Should Coexist

You can assign tags such as `1.4.2` or `git-<short-SHA>` for human discoverability. After publishing, however, deployment manifests should pin:

```text
registry.example.com/team/orders-api@sha256:<VERIFIED_ACTUAL_DIGEST>
```

Or include both the descriptive tag and digest:

```text
registry.example.com/team/orders-api:git-abc123...@sha256:<ACTUAL_DIGEST>
```

**The digest** determines the content when the registry resolves a reference by digest; the tag is descriptive. Registry configurations with immutable tags help, but do not replace signatures, provenance, authorization, or retention policies.

## 10. Sample Pipeline to Build and Publish from a Verified Commit

The shell snippet below is a **template release step for an authorized CI runner**. It is not a script to run on a laptop in the lab section because variables, registry credentials, and organizational policies must be supplied.

### 10.1. Inputs Set by CI

| Variable | Provided By? | What to Check |
|---|---|---|
| `EXPECTED_COMMIT` | CI event/release approval | **Full commit SHA** matching the source authorized for release |
| `IMAGE_REPO` | Reviewed CI config | Approved registry/repository, never taken directly from PR input |
| Registry credentials | Secret manager/OIDC/job identity | Push permission scoped to the right repository, shortest practical lifetime |
| Buildx builder | Trusted runner setup | Platform, network, provenance support, isolation |
| Dockerfile/context | Verified Git checkout | Contains no unauthorized inputs outside Git |

Sample script:

```bash
#!/usr/bin/env bash
set -euo pipefail

# These variables must come from an approved CI job.
test -n "$EXPECTED_COMMIT"
test -n "$IMAGE_REPO"

# Checkout must occur BEFORE this script.
ACTUAL_COMMIT=$(git rev-parse HEAD)
test "$ACTUAL_COMMIT" = "$EXPECTED_COMMIT"
test -z "$(git status --porcelain --untracked-files=all)"

# Do not pick the latest branch HEAD if the event SHA differs.
SHORT=$(git rev-parse --short=12 HEAD)
TAG="git-$SHORT"

# Store metadata outside Docker build context; clean up temp file on exit.
META_FILE=$(mktemp)
trap 'rm -f "$META_FILE"' EXIT

# When supported by Buildx/registry, generate provenance and SBOM with the image.
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --build-arg SOURCE_COMMIT="$ACTUAL_COMMIT" \
  --label "org.opencontainers.image.revision=$ACTUAL_COMMIT" \
  --provenance=mode=min \
  --sbom=true \
  --metadata-file "$META_FILE" \
  --tag "$IMAGE_REPO:$TAG" \
  --push \
  .

# jq must be available in the CI runner.
DIGEST=$(jq -er '."containerimage.digest"' "$META_FILE")
case "$DIGEST" in
  sha256:*) ;;
  *) echo "Invalid/missing registry digest" >&2; exit 1 ;;
esac

PINNED_IMAGE="$IMAGE_REPO@$DIGEST"
printf 'Commit: %s\nImage: %s\n' "$ACTUAL_COMMIT" "$PINNED_IMAGE"

# Verify the newly published object is retrievable from the registry.
docker buildx imagetools inspect "$PINNED_IMAGE"
```

**Notes:**

1. This template requires Bash, Git, Docker Buildx, `jq`, a registry supporting push, and BuildKit capable of generating attestations; **do not run verbatim without real identity and repository setup**.
2. `--platform linux/amd64,linux/arm64` requires a builder supporting multi-platform builds; if the project supports only one tested platform, specify only that platform.
3. `--metadata-file` writes build metadata; `containerimage.digest` typically records the output digest when returned by the exporter, but you must **fail if absent** rather than inferring from a tag or local `.Id`.
4. `--provenance` and `--sbom` **request metadata generation**; they do not by themselves prove the metadata was signed by a production-trusted signer.
5. In the example, `META_FILE` is created in a temporary directory outside the Git build context and cleaned up when the job ends; CI must **save the digest with the release record** before the temporary file is deleted. If the organization stores metadata as an audit artifact, write it to a controlled location and ensure build output files do not accidentally become inputs to the next build.
6. Never pass secrets via `--build-arg`; build arguments and provenance metadata can be exposed. `SOURCE_COMMIT` is public release information, not a credential.

### 10.2. Why Must the Digest Be Captured After `--push`?

The local image ID (`.Id`/config digest) and the remote **manifest/index digest** are not the same value in all cases. For a multi-platform image, the registry typically stores an index referencing multiple platform manifests. Copying across mirrors or converting media types can also produce a different manifest digest.

The source of truth for deployment is the **digest on the target registry**. Therefore:

```text
CI builds source commit X
         ↓
push registry.example.com/team/api:git-abc123
         ↓
Registry reports sha256:D
         ↓
Release record = (X, D, platform set, metadata/verifications)
         ↓
Deploy registry.example.com/team/api@sha256:D
```

Do not use `git rev-parse HEAD` as the image digest name or take `docker image inspect .Id` and concatenate it into `repo@sha256:...` without checking the actual manifest/index.

### 10.3. Build Once, Promote by Digest

An auditable model is to **build once**, test the published artifact, and then promote **the same digest** from development → staging → production (or keep the same digest across environments on the same registry).

If an image must be copied to another registry:

- Verify the destination registry preserves the exact manifest/index bytes or record the **new digest** if conversion occurs.
- Transfer/locate the corresponding signatures, attestations, and SBOM bound to the artifact.
- Re-verify the subject digest on the destination registry.
- Do not treat identical `tag` strings across two registries as proof of equality.

**Build once does not mean identical runtime config.** Environments still have different secrets, networks, volumes, and feature flags; test behavior-affecting differences separately.

## 11. Example Integration with a Controlled CI Workflow

A standard pipeline typically has these phases:

| Phase | Work | Verifiable Output |
|---|---|---|
| Source | Check out exact event commit, validate protected ref and clean tree | `source_commit` + repository identity |
| Validate | Lint/test source, check Dockerfile, lockfile, secrets | Test exit code and result logs |
| Build | BuildKit/Buildx with pinned platform and inputs | Image/attestation per capability |
| Publish | Push artifact with an identity scoped to the target repo | Registry digest, image index/manifests |
| Verify | Verify signer, provenance, subject, commit/builder | Policy result PASS/FAIL |
| Test artifact | Pull/run the **exact published digest** | Behavioral tests and runtime security invariants |
| Promote | Write deploy manifest using `@sha256` | Release approval and immutable reference |
| Observe | Smoke tests, health, logs, rollback plan | Post-deployment evidence |

### 11.1. A Workflow Must Not Trust PR Data to Choose the Publish Target

If a job receives a pull request from an external contributor, the submitter can modify the Dockerfile, shell scripts, or CI configuration on that branch. **Never grant private signing keys, long-lived registry push tokens, or production deployment modification rights to a job running untrusted code.**

Separation model:

```mermaid
flowchart LR
    P["Pull request / untrusted code"] --> T["Sandbox build + test only"]
    T --> R["Review + merge / protected release ref"]
    R --> B["Trusted release builder"]
    S["Scoped registry identity"] --> B
    B --> I["Signed/attested image + digest"]
    I --> G["Policy gate"]
    G --> D["Deploy after approval"]
```

Restrict workflow `permissions`, separate runners, manage secrets via OIDC or a secret manager, and avoid "untrusted PR code running against a shared machine's privileged Docker socket".

### 11.2. Example Workflow Logic in Pseudo-YAML

This is **pseudo-YAML describing the pipeline**, not standard syntax for any specific CI provider:

```yaml
trigger:
  event: protected-release
  commit: exact-event-commit

jobs:
  verify-source:
    steps:
      - checkout-exact-commit
      - assert-head-equals-event-sha
      - assert-clean-context
  build:
    needs: [verify-source]
    steps:
      - run-source-tests
      - build-with-pinned-inputs
      - push-image-and-record-digest
  verify-artifact:
    needs: [build]
    steps:
      - verify-signature-and-provenance
      - assert-attestation-subject-and-commit
      - pull-and-test-published-digest
  deploy:
    needs: [verify-artifact]
    approval: production-release-policy
    steps:
      - use-digest-not-floating-tag
      - run-smoke-tests-and-save-evidence
```

GitHub Actions, GitLab CI, Jenkins, Tekton, or another system each require **their own schemas and credentials**. When implementing, pin versions/commit SHAs of workflow actions/plugins per policy and verify identity and appropriate permissions; do not copy pseudo-YAML expecting CI to interpret it directly.

### 11.3. Why Must the Artifact Be Re-Verified After Publishing?

Suppose a test in job A runs local image `team/api:latest`. Job B rebuilds and pushes that tag. The deploy job simply runs `team/api:latest`. Even if every job reports green, production may receive untested bytes.

The solution is to **pass the digest between jobs as an immutable output** and test the artifact by that digest:

```bash
# TEMPLATE: set PINNED_IMAGE = repository@sha256:<actual-digest>
docker pull "$PINNED_IMAGE"
docker image inspect "$PINNED_IMAGE" \
  --format 'LocalID={{.Id}} RepoDigests={{json .RepoDigests}}'
```

Do not treat a successful pull as a substitute for unit/integration/security tests. In production, test along the actual ingress path and real configuration, not just a `docker run` printing a single line.

## 12. OCI Image Labels and Provenance: Useful but Not the Same

OCI defines widely used labels to describe an image:

```dockerfile
ARG SOURCE_COMMIT=unknown
ARG SOURCE_URL=unknown
LABEL org.opencontainers.image.revision="$SOURCE_COMMIT"
LABEL org.opencontainers.image.source="$SOURCE_URL"
LABEL org.opencontainers.image.title="orders-api"
```

This works when `SOURCE_COMMIT` and `SOURCE_URL` are verified by CI. If someone manually runs:

```bash
docker build \
  --build-arg SOURCE_COMMIT="fake-source-sha" \
  -t orders-api:fake .
```

the image can easily carry a forged label. **A label is not a digital signature.**

### 12.1. What Does a Trustworthy Chain of Evidence Require?

```text
Image registry digest
       ├── OCI labels: human-readable revision/source claims
       ├── Signature: identity/key signing the artifact or attestation
       ├── Provenance: builder, source commit, materials, subject
       ├── SBOM: package/component inventory
       └── CI/test policy: release approved for deployment
```

To use provenance as a gate, the verifier must:

1. Verify the signature/certificate identity against the trust root.
2. Compare the attestation's **subject digest** with the digest to be deployed.
3. Compare the source repository/commit with the approved release.
4. Compare the builder/workflow against the organization's allowlist.
5. Confirm attestation schema/type, dependencies, and parameters match policy.
6. Never allow missing metadata or unverified metadata to default to PASS.

An attestation is merely a **self-asserted claim** without a trust chain. A valid signature from an unauthorized identity must also be rejected by policy.

### 12.2. Buildx Provenance Does Not Automatically Guarantee Reproducible Builds

`--provenance=mode=min` and `--provenance=mode=max` instruct the builder to generate different levels of metadata when supported, however:

- Metadata can disclose build parameters; avoid secrets in `ARG`.
- Not every exporter/image store/registry preserves or exposes attestations.
- Every provenance statement must be bound to the **exact subject** and identity-verified.
- A build with valid provenance may still not be bit-reproducible or may contain CVEs.

SBOMs and vulnerability scanning answer different questions than provenance. They complement origin checks rather than replacing them.

## 13. Deploying an Exact Image Digest in Docker Compose

After the pipeline has published/verified the artifact, the deployment environment should use an immutable reference:

```yaml
services:
  api:
    image: registry.example.com/team/orders-api@sha256:<APPROVED_DIGEST>
    restart: unless-stopped
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    ports:
      - "127.0.0.1:8080:8080"
```

This is a **template**; do not run verbatim without an appropriate registry, digest, and application. `read_only`, `cap_drop: ALL`, and user/runtime policies must be tested with the application; not every workload can apply them identically.

### 13.1. Do Not Edit Only a Tag and Expect the Image to Change Safely

For a rollout:

1. CI outputs `IMAGE_REPO@sha256:DIGEST`.
2. The release owner verifies that the digest was tested and approved for release.
3. The Compose/GitOps manifest uses that exact digest.
4. `docker compose config` confirms the image reference after interpolation.
5. `docker compose pull` fetches the artifact by exact digest.
6. `docker compose up -d` applies the service change when recreation is needed.
7. Observe the actual container, smoke tests, health, logs, and rollback criteria.

`docker compose restart` restarts existing containers and **does not guarantee pulling a new image digest or applying config changes**. `docker compose up -d` can recreate containers when image/config changes are detected; operators must still verify runtime behavior.

### 13.2. Release Records Must Capture the Full Source → Artifact Pair

| Field | Role |
|---|---|
| Repository URL / project | Identifies official code origin |
| Full Git commit SHA | Identifies source snapshot |
| Git tree / submodule revisions (if used) | Confirms source scope |
| CI workflow/run ID | Links to build job and approval |
| Dockerfile/context revision | Explains build definition |
| Base image/dependency policy | Controls inputs outside Git |
| Builder/toolchain/platform | Explains build differences across runners |
| OCI image digest / index digest | Actual artifact in the registry |
| Signature/provenance verification | Verifies publisher, source, builder, subject |
| Test/scan results | Quality and policy evidence |
| Deployed digest per environment | Confirms production runs the approved artifact |
| Rollback digest + data compatibility | Recovery to a specific artifact |

A release sheet listing only `app:v1.4.2` without commit/digest makes investigating an incident months later far more difficult.

### 13.3. Roll Back by Digest, Not by a Tag That Can Drift

Example where rollout D2 fails while D1 remains valid:

```text
Release R1: commit A → digest D1 (tested)
Release R2: commit B → digest D2 (rolled back)
Rollback:   redeploy digest D1 per approval
```

Do not assume `v1.4.1` still points to the old bytes. Also do not assume rolling back the image is sufficient to restore a database schema/volume after a data migration. A config and data compatibility runbook is required.

## 14. Build Reproducibility: Verify Systematically Instead of Guessing from the Digest

### 14.1. Behavioral Comparison Differs from Byte-for-Byte Comparison

For instance, two builds from the same commit A both print `hello-from-commit-A`. This is a small **behavioral equivalence** check in the lab. One cannot conclude the two images have the same digest, because:

- The base image tag may have been updated.
- BuildKit, compression, or metadata timestamps may differ.
- File ownership, modes, locale, or layer packing order may differ.
- Re-downloaded network dependencies may have changed.
- Buildx may export different **manifest/index media types** depending on the exporter/registry.

To evaluate reproducibility, specify the **artifact level**:

1. Do the binaries inside the container have the same checksum?
2. Do the root filesystem/layers have equivalent contents?
3. Is the image config digest the same?
4. Is the OCI manifest digest the same?
5. Is the multi-platform index digest the same?

A mismatch at level 5 does not necessarily mean level 1 differs; conversely, matching binary checksums do not guarantee the entire image came from a trusted source.

### 14.2. Source Date Epoch and Build Time

Some toolchains and BuildKit support mechanisms like `SOURCE_DATE_EPOCH` to normalize timestamps or make inputs deterministic. However, **setting this variable alone cannot guarantee 100% reproducibility**: compiler flags, filesystem metadata, package archives, and network downloads can still introduce differences.

Reproducibility tests should run **on two clean runners** under the same build input policy, compare defined digests/metrics, and record discrepancies. When outputs are not bit-identical, inspect each input layer rather than merely disabling cache or adding an environment variable.

### 14.3. Valid Cache Is an Optimization; Unexpected Cache Is an Input Issue

BuildKit cache exists to avoid repeating steps whose inputs/cache keys allow reuse. Cache is not inherently wrong just because a prior layer appears in the build output.

Questions to ask when suspecting a stale image:

- Is the new file actually in the build context, or was it excluded by `.dockerignore`?
- Does the Dockerfile `COPY` reference the right path and stage?
- Is the build context `.`, a remote Git repo, or another directory?
- Is there a `RUN curl .../latest` step or external state read **not modeled as an input**?
- Is CI pulling an old tag instead of the newly built digest?
- Was the container recreated with the new artifact or only `restart`ed?

`--no-cache` is useful to **diagnose** certain situations, but does not fix the root cause of a build lacking pinned inputs.

### 14.4. Verifying the Source Snapshot When Non-Git Inputs Exist

If there are code generators, submodules, LFS, vendored dependencies, or CI-generated config files:

| Input Type | How to Record and Reproduce |
|---|---|
| Source commit | Full SHA, repository identity, protected release ref |
| Submodule | Exact pinned commits and fetch permissions |
| Git LFS | Pointer object + resolved content hash |
| Generated code | Generator version, input hash, deterministic process |
| Secret mounts | Record secret type/identity (never value) and usage policy |
| Dependencies | Lockfiles, checksums, mirror/registry identity |
| Base image | Manifest/index digest and platform |
| Build environment | Builder image/version, platform, flags, allowed env |

Never record secret values in provenance for the sake of "complete evidence"; record only the secret identity/type or applicable policy, and verify the source provider. Outputs containing sensitive information must have purpose-based access controls.

## 15. Security Controls for Pipelines Building from a Fixed Commit

### 15.1. Commit Pinning Must Be Paired with Release Authorization

A full SHA identifies a snapshot, yet an attacker can still introduce a malicious commit into a repository if branch/ref permissions or workflows are compromised. Therefore:

- Protect release branches/tags and require appropriate code review.
- Restrict permissions to edit workflows, Dockerfiles, build scripts, and dependency lockfiles.
- Do not automatically trust forks/untrusted PRs with release credentials.
- Record run ID, repository, event commit, source policy, and approver.
- Maintain a way to revoke a digest/release discovered to be untrusted.

### 15.2. Do Not Let Commit SHAs or Ref Names Become an Injection Channel

A Git commit SHA is normally a validated hex hash string, but values from workflow inputs, PR titles/branch names, and repository variables can be externally controlled.

Do not interpolate untrusted inputs directly into shell code. Pass them via properly quoted environment variables/arguments, validate image tag and repository patterns, and avoid using PR inputs as shell commands or uncontrolled Dockerfile paths.

### 15.3. Securing the Image Registry and Provenance

- Push only from trusted release jobs to approved repositories.
- Deployment identities should only have `pull` permission on required repositories.
- Avoid plaintext passwords/tokens in `docker login -p`; use stdin/credential helpers/secret managers.
- If signing images, protect the signing identity/key and verify the subject digest.
- Store/publish provenance and SBOMs as supported by toolchain/registry; verify them via policy.
- Registry retention must preserve manifests/blobs and metadata required for rollback/audit.
- Monitor tag overwrites, artifact deletions, and anomalous access if the registry provides audit logs.

### 15.4. Building an Image from Git Does Not Replace Runtime Requirements

An image with valid provenance can still contain vulnerabilities or run with excessive privileges. After verifying source/digest, continue checking:

- Non-root runtime user if supported by the workload.
- Restricted capabilities, read-only rootfs, and minimal mounts.
- No arbitrary mounting of the Docker socket or sensitive host paths.
- Secret delivery and network policy.
- Resource limits, healthchecks, graceful shutdown, and observability.

**Supply-chain provenance proves origin conditions per policy; it does not make a container inherently secure in production.**

## 16. Troubleshooting When an Image Does Not Match the Source Commit

| Symptom | Primary Hypothesis | How to Verify / Fix |
|---|---|---|
| Label says commit A, code behaves like B | Wrong label passed, modified build context, or source re-fetched | Compare event SHA, `git rev-parse HEAD`, worktree, code inside artifact |
| Pipeline run twice on same branch yields different output | Branch advanced, base tag/deps drifted, different toolchain | Pin commit, base digest, lockfile, builder/platform |
| `git status` clean but image has non-Git files | Ignored file still present in Docker context | Audit `.dockerignore` and input snapshot |
| Build misses source changes | Wrong context directory, `.dockerignore` excludes file, cache/stage mismatch | Log build context, `COPY`/multi-stage, and expected files |
| `git checkout <sha>` reports object missing | Shallow clone/fetch missing commit or wrong remote | Fetch exact approved commit, check reachability |
| Release tag points to different commits across runners | Tag moved or different remote/ref policy | Resolve full SHA, enforce protected/signed tag policy |
| PR job builds merge commit but labels head SHA | Misunderstood CI event semantics | Record exact checked-out commit, PR source, and merge result |
| Dockerfile uses `FROM image:latest` and rebuild differs | Mutable base image | Pin digest and update with review |
| Same source, different image ID | Timestamps, dependencies, builder/platform, labels | Compare artifact levels and inputs; do not jump to "wrong code" |
| Metadata digest empty after push | Exporter/builder/tool version did not provide expected field | Inspect build output, registry descriptor; fail release gate |
| Local image ID differs from remote digest | Config ID differs from manifest/index digest | Run `buildx imagetools inspect` on remote and compare release metadata |
| Buildx image shows `unknown/unknown` platform | Attestation descriptor or OCI metadata | Classify descriptor rather than deploying as an application |
| `docker pull` by digest says manifest unknown | Wrong repo, GC deleted digest, registry mirror/copy changed descriptor | Check target registry, retention, actual digest |
| `exec format error` on arm64 node | Build/push missing arm64 manifest or wrong binary architecture | Check platform index, test on target node |
| Docker Compose still runs old image | Only `restart`ed, or YAML digest not updated/recreated | Check `docker compose config`, inspect container, run `up -d` on right project |
| Local app test passes, production fails | Different runtime env/secrets/network/volumes | Test published artifact + deployment contract, not just build |
| Registry tag has same name but different manifest | Tag overwritten or mirror altered content | Pin/verify digest after push, enforce immutability policy |
| SBOM/provenance missing after `--load`/archive | Image store/export path does not retain full metadata | Use supported registry-compatible exporter/discovery |
| Cannot rebuild identical digest | Non-deterministic metadata/archives | Control timestamps, dependencies, toolchain; measure at the right artifact level |
| CI detects token in build logs | Secret passed via ARG, echo, or copied context | Revoke/rotate token, fix secret injection and scanning |
| Publish from untrusted PR succeeds | Overly broad CI/registry permissions, wrong workflow trigger | Revoke permissions, audit artifacts, separate release job and review |

### 16.1. Decision Flowchart

```mermaid
flowchart TD
    A["Image does not match expected source"] --> B{"Exact CI event SHA?"}
    B -->|"No"| C["Fix checkout/ref and event semantics"]
    B -->|"Yes"| D{"HEAD matches and context clean?"}
    D -->|"No"| E["Check git status, ignored files, .dockerignore"]
    D -->|"Yes"| F{"Base/deps/builder pinned?"}
    F -->|"No"| G["Pin inputs, toolchain, platform"]
    F -->|"Yes"| H{"Post-push image digest recorded?"}
    H -->|"No"| I["Check exporter/metadata and registry"]
    H -->|"Yes"| J{"Provenance subject/source/identity valid?"}
    J -->|"No"| K["Reject release, investigate build identity"]
    J -->|"Yes"| L{"Deploy runs exact digest and tests pass?"}
    L -->|"No"| M["Compare Compose config, runtime, rollback"]
    L -->|"Yes"| N["Save release evidence and monitor"]
```

## 17. Pre- and Post-Deployment Release Verification Runbook

| Phase | Action | Minimum Evidence |
|---|---|---|
| Preflight | Identify CI event, repository, protected ref, commit SHA | Repo identity + expected commit |
| Checkout | Verify `HEAD` and clean worktree, control non-Git inputs | Actual commit, context metadata |
| Build | Use reviewed Dockerfile/base/deps/platform | Build logs, builder/toolchain, tests |
| Publish | Push with scoped identity, do not overwrite unapproved artifacts | Actual registry digest |
| Verify | Signature/provenance/SBOM/scan per release policy | Subject digest, signer, source, builder, results |
| Test artifact | Pull/run exact published image digest | Unit/integration/smoke results |
| Deploy | Update manifest with `@sha256`, controlled rollout | Config, container image identity |
| Observe | Health/readiness, logs/metrics, data/security invariants | Timestamped post-deploy evidence |
| Rollback | Use previously approved digest when needed | Rollback digest, data compatibility |
| Post-release | Store release record and action items | Source → digest → environment mapping |

### 17.1. Pre-Release Checklist

1. Has the **full Git commit SHA** been identified from an approved CI event?
2. Was `HEAD` checked out and verified against that commit without auto-updating a branch tip?
3. Were the Git working tree and ignored/untracked files in the context checked?
4. Are the ref, workflow, Dockerfile, and dependency lockfiles protected?
5. Are submodule/LFS/generated code inputs recorded if present?
6. Was `.dockerignore` checked to avoid exposing `.env`, private keys, or unnecessary files?
7. Are the base image digest pinned and dependencies locked per policy?
8. Are builder/platform/toolchain versions and non-sensitive build parameters recorded?
9. Does the CI identity have `push` permission only for the exact target repository?
10. Are privileged credentials withheld from untrusted PRs?
11. Were appropriate tests and security scans run before approval?
12. Was the **post-push manifest/index digest** retrieved from the registry rather than confusing it with the local image ID?
13. Were the published platforms verified and tested?
14. Were the attestation subject, signer identity, source commit, and builder/workflow verified per policy?
15. Was the actual artifact tested by digest rather than rebuilding a separate image and treating it as tested?
16. Was the `source commit → image digest` pair stored along with the release/run ID?
17. Does the deployment manifest use `@sha256` instead of a floating `latest` tag?
18. Are post-rollout smoke tests, health, resource/data/security checks in place?
19. Is there a rollback digest and database/schema compatibility assessment?
20. Are retention/registry mirrors and tracing mechanisms ready in case a CVE or incident occurs?

### 17.2. What Counts as Done?

A release can be considered **verified** when:

- The source revision is explicitly known and meets release policy.
- The image output has a concrete registry digest.
- All required provenance/signature/testing evidence has passed.
- The actual deployment runs the exact digest/platform and behaves as expected.
- Data and security invariants remain intact during rollout.
- A rollback path and incident-response record exist.

**Do not mark CI/CD integration complete just because `docker build` exited with 0.** That is only one step in the process.

## 18. Self-Check Questions

1. Why is `docker build -t app:latest .` insufficient to know the exact source revision?
2. How do the `main` branch and a full commit SHA differ when CI runs with a delay?
3. Is a Git tag `v1.4.2` guaranteed immutable simply because its name looks like a version?
4. What does `git rev-parse HEAD` prove, and what does it not prove?
5. How do Git commit SHA, Git tree, and Docker build context differ?
6. Why can a clean `git status --porcelain` still put ignored files into an image?
7. How do `.gitignore` and `.dockerignore` differ in function?
8. If the Dockerfile is at `infra/Dockerfile` but the context points to the wrong directory, what can go wrong?
9. Why must the CI event commit be verified against the actual `HEAD`?
10. When building a pull request, does whether CI checks out a merge commit or head commit affect metadata?
11. In the lab, why does image A print something different from image B?
12. In the lab, why can the `mislabelled` image print code B while its label says A?
13. Is OCI `org.opencontainers.image.revision` a digital signature?
14. Why might two builds from the same commit not have the same image digest?
15. What risk does pinning `FROM image@sha256:...` solve, and what does it not solve?
16. Does `SOURCE_DATE_EPOCH` automatically make every build bit-for-bit reproducible?
17. Why can lockfile versions still be insufficient if a dependency artifact is altered?
18. Is BuildKit cache a bug by default or a conditional optimization mechanism?
19. What should be checked when code was edited yet the build still runs an old binary?
20. How does local `docker image inspect .Id` differ from the OCI registry manifest/index digest?
21. For a multi-platform image, does the same index digest mean amd64 and arm64 run the exact same binary bytes?
22. Why must the digest be retrieved **after push** from the target registry?
23. Why do a local image test step and a rebuild-to-push step not automatically test the same artifact?
24. How do signatures, provenance, SBOMs, and vulnerability scans complement each other?
25. Does `--provenance=mode=min` automatically guarantee attestations were signed by a trusted production identity?
26. Why should untrusted PRs not receive production registry push tokens or signing keys by default?
27. Why should workflow actions/plugins be pinned to reviewed revisions in critical CI?
28. How does Compose `image: repo@sha256:digest` differ from `image: repo:stable` in rollout control?
29. Does `docker compose restart` guarantee pulling a new image digest?
30. If production must roll back, what data factors besides the image digest must be considered?
31. When copying an image across registries, why might you need to re-verify digests/attestations?
32. Which metadata should be retained to trace from a production-running image back to its source commit?

### Reference Hints

- **Questions 1–5:** Branches/tags are mutable refs; commit SHA identifies a Git snapshot; build context can contain non-Git inputs.
- **Questions 6–10:** Control ignored files, `.dockerignore`, context path, and actual CI checkout. PR merge results have a different commit identity than the contributor head.
- **Questions 11–14:** Lab A/B have different code; a caller-supplied label can be spoofed. Same commit does not guarantee identical output digests.
- **Questions 15–19:** Pinning base digest and locking inputs reduces drift; reproducibility also depends on toolchain, time, cache/dependencies; debugging must target the right build context.
- **Questions 20–23:** Local image ID differs from manifest/index; multi-platform builds have distinct bytes; post-push digest and testing the exact artifact form the foundation of release traceability.
- **Questions 24–27:** Provenance/identity require verification, SBOM/scan complement them. Release jobs must be separated from untrusted PRs and pin action/tool versions.
- **Questions 28–32:** Deploy by digest, recreate when config/image changes, account for data on rollback; registry copies and release records must be verified separately.

## 19. Conclusion

To **build a Docker image from a deterministic source version**, start with a **full Git commit SHA** approved by CI, check it out accurately and inspect the build context, then lock non-Git inputs that affect output. After building/pushing, capture the **OCI manifest/index digest from the registry**, verify provenance and quality against policy, and deploy the exact tested `repository@sha256:digest`.

Git SHA answers **"which source code?"**, image digest answers **"which artifact?"**, and provenance/signatures/CI policy answer **"who built it, by which process, and why is it trusted?"**. They complement—not replace—each other. A pipeline that gets this linkage right enables teams to control releases, reproduce bugs, investigate security incidents, and roll back with evidence instead of relying on a mutable `latest` tag.
