# Publishing and Consuming Container Images with the Bitbucket Registry

A team developing the `checkout-api` application on Bitbucket wants to execute a full workflow: review pull requests (PRs), run tests with **Bitbucket Pipelines**, package the application into a **container image**, store the build in an access-controlled location, and then use **that exact image** for testing and deployment. Storing images as large files inside a Git repository misuses Git; keeping images temporarily inside a single Pipelines step also fails long-term usage needs. **Bitbucket Packages Container Registry** is the right place to publish, manage tags/digests, enforce permissions, and pull images later.

This lesson belongs to the **Packages and Releases** chapter of the **COLLABORATION_BITBUCKET** module: organizing collaboration through workspaces, Git repositories, permissions, branches, pull requests, code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and security measures in team release workflows. Technical details apply to **Bitbucket Cloud** and **Bitbucket Packages Container Registry** at `crg.apkg.io`, not a self-hosted registry or Bitbucket Data Center. Workspace/repository names, code, hostnames, and values in examples are hypothetical; never test against Production.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish a Dockerfile, local Docker image, running container, image registry, Pipelines artifact, and Git repository.
2. Explain the image naming structure `crg.apkg.io/<workspace-slug>/<package-name>:<tag>` and digest-based references.
3. Verify eligibility for Bitbucket Packages on **Standard/Premium** plans, package creation permissions, and linked repository scope.
4. Create a container package with **Private** or **Internal** visibility as required.
5. Create an Atlassian API token with `read:package:bitbucket` / `write:package:bitbucket` scopes and log into Docker securely.
6. Use the Docker CLI to build, push, pull, and run a test image; inspect tags/digests in the Bitbucket UI.
7. Publish images automatically from Bitbucket Pipelines using **native Pipelines credentials** or the `bbc-packages-push-container-image` pipe.
8. Consume published images in other environments without granting excessive Write permissions.
9. Understand that tags are mutable by default, how to enable **immutable tags**, how to protect releases with digests, and rollback procedures.
10. Troubleshoot authentication errors, permissions, Docker daemon issues, upload limits, storage/network billing, and registry OCI API limitations.

## 2. Where Do Images Sit in the Git → CI → Release Flow?

```mermaid
flowchart TD
    A["Bitbucket Git repository<br/>Dockerfile + source code"]
    B["PR review + merge checks"]
    C["Bitbucket Pipelines<br/>test + docker build"]
    D["Bitbucket Packages<br/>crg.apkg.io/workspace/package:tag"]
    E["Package UI<br/>repository link + access policy"]
    F["Docker pull with Read credential"]
    G["Sandbox / Staging / Production<br/>run exact approved digest"]
    H["Commit + pipeline history<br/>and release evidence"]
    A --> B --> C --> D
    D --> E
    D --> F --> G --> H
    C --> H
```

| Component | Role | Example | Replaces Image Registry? |
| --- | --- | --- | --- |
| **Git repository** | Stores source code, Dockerfile, pipeline YAML, and commit history. | `checkout-api`. | **No**: do not commit image binaries into Git. |
| **Dockerfile** | Recipe for building an image. | `FROM python:3.12-alpine`, `COPY ...`. | No: must be built to produce an image. |
| **Docker image** | Artifact comprising manifest, layers, metadata, and runtime config. | `checkout-demo:lab-01`. | Local images are not automatically available to other machines. |
| **Docker container** | Running instance created from an image. | Container serving port 8080. | No: a container is not a release repository. |
| **Bitbucket Packages Container Registry** | Stores images/tags/digests in workspace namespace with repo permissions. | `crg.apkg.io/acme-eng/checkout-demo:git-...`. | **Yes**, for publishing/pulling container images. |
| **Pipelines artifact** | Passes files between steps, downloads CI output files/reports. | `dist/**`, test reports. | Not a long-term image store; has its own retention window. |
| **Deployment environment** | Deployment context, permissions, variables, and history. | Test/Staging/Production. | Does not replace container registry storage. |

**Remember three verbs:** `docker build` creates an image in a Docker daemon; `docker push` uploads an image to a registry; `docker pull` downloads an image to another Docker daemon. Building does not mean published; publishing does not mean Production is running that version.

## 3. Prerequisites and Product Scope

**Bitbucket Packages** reached GA for its container registry on **03/12/2025**. Current Cloud docs require a workspace on **Standard or Premium**, not Free. Other Bitbucket Packages registries now include npm, Maven, PyPI, and NuGet, while **container images use the dedicated `crg.apkg.io` hostname**.

Before practicing, verify:

1. The Bitbucket Cloud workspace is on **Standard/Premium** and Packages is enabled under actual plan/billing.
2. The workspace is linked to an **Atlassian organization** if required by setup; admins see Packages in the workspace.
3. Repository `checkout-api` exists with clear Read/Write/Admin policies.
4. A **repository Admin** can create a container package and link it to the repository prior to pushing.
5. Local machine has a working Docker CLI and Docker Engine; Pipelines uses a Docker-enabled runtime or suitable Linux Docker runner.
6. Publishers hold the right **API token scope** and Write permission on the linked repository.
7. Pullers hold the right Read scope and sufficient access based on **Private/Internal** status.
8. The team knows how to monitor **Packages Storage** and **Packages Network** charges without assuming unlimited storage/egress.

**Plan distinction:** Standard/Premium here is the **prerequisite for Packages**; other Bitbucket features such as deployment permissions or Dynamic Pipelines have separate plan requirements. Never escalate to Admin or upgrade plans to work around a Docker error without identifying the root cause first.

## 4. Registry Image Address Structure

An image reference consists of:

```text
crg.apkg.io/acme-eng/checkout-demo:lab-001
└─host─┘ └workspace┘ └package name┘ └tag┘

Digest example:
crg.apkg.io/acme-eng/checkout-demo@sha256:<64-hex-digest>
```

| Part | Meaning | Notes |
| --- | --- | --- |
| `crg.apkg.io` | Bitbucket Packages **container registry** hostname. | Do not use `bitbucket.org` or npm/Maven registry hosts for `docker push`. |
| `acme-eng` | **Workspace slug**, not repository slug. | Use the actual slug; workspace display names do not always match slugs. |
| `checkout-demo` | **Package/image name** created and attached to a repository. | Must match the package in the Bitbucket UI. |
| `lab-001` | Human- or automation-friendly tag. | **Mutable** by default unless protected. |
| `sha256:...` | Content digest of the manifest/image recorded by the registry. | Use for promote/release flows needing exactness; never fabricate digests. |

**Common pitfall:** A package is **linked to a repository** for permission inheritance, yet the image path remains **`crg.apkg.io/<workspace>/<package>`**—do not insert `<project>/<repository>` into the URL.

### 4.1. Tags Are Not Digests

```text
Tag:     crg.apkg.io/acme-eng/checkout-demo:v1.8.0
Digest:  crg.apkg.io/acme-eng/checkout-demo@sha256:<real-digest>
```

`v1.8.0` is a **named pointer** that can shift to another image if overwritten, unless the workspace enables an immutable tag policy for that name. A digest pins specific manifest content; deploying by digest ensures environments run **the exact approved image**.

Never confuse a **Git tag** (marking a commit in Git) with a **Docker image tag** (referencing an image in a registry). A release can involve both; explicitly record the mapping commit SHA → pipeline run → image digest.

## 5. Creating the Package Before Pushing and Choosing Access

Per the official **Working with the container registry** guide, you **must create the package representing the image before pushing**:

1. Open your Bitbucket Cloud workspace with Packages enabled.
2. In the navigation bar, select **Create → Package**.
3. Enter the **Package name**—for example, `checkout-demo`.
4. Choose the repository to link, e.g., `acme-eng/checkout-api`.
5. Choose **Private** or **Internal** access.
6. Click **Create** and confirm the package appears in the repository/workspace **Packages** list.

Later, you can open **Repository → Packages → select package → Edit access** to switch between Private and Internal when authorized.

### 5.1. Private or Internal?

| Mode | Who Can Pull? | When to Choose | Risks to Watch |
| --- | --- | --- | --- |
| **Private** (default) | Principals with Read on the **linked repository**, plus valid auth. | Internal apps, sensitive builds, unreleased artifacts. | CI in other repos cannot automatically read it solely from sharing a workspace. |
| **Internal** | **Workspace members** can read/pull the image even without access to the source repository. | Shared base images or internal tools across teams in the **same workspace**. | Broadens image content visibility to all workspace members; not public Internet. |

**Internal does not mean public or anonymous.** A member permitted to pull an Internal package must still log into the package registry properly. Internal also **does not grant access to view the source repository**, comment on PRs, or alter tags.

### 5.2. Package Permissions Inherited from the Repository

| Repository Role | Container Package Actions | Notes |
| --- | --- | --- |
| **Admin** | Create packages attached to the repo, delete the entire image/package, and manage settings. | Deletion is destructive and requires review. |
| **Write** | Push images/tags and delete **tags** per policy. | Does not automatically allow deleting the entire image/package. |
| **Read** | Pull existing images/tags. | Cannot push. |
| **Internal read** | Workspace members without repo Read can still **pull Internal packages**. | Does not elevate to Write or grant source access. |

A token with valid package scopes **is still constrained by principal/visibility permissions**. A `write:package:bitbucket` API token does not turn a repo Read user into a repo Write publisher. Similarly, Bitbucket Pipelines native tokens are scoped to the running repository and do not automatically read packages across every repo in the workspace.

## 6. Logging into Docker with an Atlassian API Token

### 6.1. Creating a Least-Privilege Token

For local machines or tools outside Bitbucket Pipelines:

1. Open `https://id.atlassian.com/manage-profile/security/api-tokens`.
2. Select **Create API token with scopes**, setting a specific name and expiration.
3. Select `read:package:bitbucket` to **pull**.
4. Add `write:package:bitbucket` only when needing to **publish/push**.
5. Save the token in a password/secret manager; never commit or send it in chat/logs.
6. Ensure the token-owning account also has **Read/Write** on the linked repository or matching Internal access.

| Task | API Token Scopes | Repo/Package Permissions Still Needed |
| --- | --- | --- |
| Pull Private package | `read:package:bitbucket` | Repo Read on linked repository. |
| Pull Internal package | `read:package:bitbucket` | Workspace member satisfying Internal rules. |
| Push new tag to existing package | `read:package:bitbucket` and `write:package:bitbucket` per Packages token docs. | Repo Write or equivalent access. |
| Create new package | Does not rely on token scope alone. | Actor must hold **Repo Admin** and use supported creation flow. |
| Delete entire package | Not a routine build-bot action. | Repo Admin, following UI/policy. |

**Do not use deprecated app passwords**, Atlassian login passwords, or Git SSH keys in place of a Packages API token. Distinguish `read:package:bitbucket` from `read:repository:bitbucket`: source read access **does not automatically** grant package registry access.

### 6.2. Interactive Docker Login Locally

```bash
# Machine with Docker CLI, network access to crg.apkg.io, and matching package access.
# Use the EMAIL of the Atlassian account that created the API token; never use the token as username.
docker login --username "developer@example.com" crg.apkg.io

# Docker prompts for Password: paste the API token at the prompt.
# Verify login succeeded; never echo tokens to screen or shell history.
```

The email above is a placeholder, **not a real account**. Use your **Atlassian account** email, never guessing a Git username. Docker may store login info in `~/.docker/config.json`; enable an OS **credential helper**, protect file permissions, and run `docker logout crg.apkg.io` when finished on shared devices.

### 6.3. Non-Interactive Login for External Automation

If a runner or tool must log in within a script, use **stdin** instead of `-p SECRET`:

```bash
# ATLASSIAN_EMAIL and BB_PACKAGE_TOKEN supplied via a secret manager.
test -n "$ATLASSIAN_EMAIL" || exit 1
test -n "$BB_PACKAGE_TOKEN" || exit 1

printf '%s' "$BB_PACKAGE_TOKEN" |
  docker login crg.apkg.io \
    --username "$ATLASSIAN_EMAIL" \
    --password-stdin
```

Never enable `set -x` while handling secrets. Passing tokens via stdin avoids command-line argument exposure, **yet does not protect** against malicious scripts reading environment variables or Docker config files. Keep runner design and credential scopes secure.

## 7. Building a Simple Image to Practice the Docker CLI

Example **learning-only** image serving an HTML page on port 8080 with Python's HTTP server. It runs under a non-root UID, needs no app key, and **is unsuitable as a Production web server**.

### 7.1. Dockerfile

```dockerfile
FROM python:3.12-alpine
WORKDIR /app
COPY index.html /app/index.html
USER 10001
EXPOSE 8080
CMD ["python", "-m", "http.server", "8080", "--bind", "0.0.0.0"]
```

### 7.2. `index.html` Contents

```html
<!doctype html>
<html lang="vi">
  <head><meta charset="UTF-8"><title>Bitbucket Packages Lab</title></head>
  <body><h1>Container image laboratory</h1></body>
</html>
```

### 7.3. `.dockerignore` File

```gitignore
.git
.env
*.pem
*.key
node_modules
dist
tmp
```

Never include secrets in the Docker build context or `ARG`/`ENV` instructions where they persist in layers/history. Use approved base images, apply security patches, and scan dependencies. For Production, pick an appropriate hardened runtime image, pin base digests/versions, and deploy a production-grade server.

### 7.4. Local Build, Run, and Smoke Test

Assuming your terminal is in the directory containing `Dockerfile` and `index.html`:

```bash
docker version
docker build --tag checkout-demo:lab-local .
docker image inspect checkout-demo:lab-local

# Run on local port 18080; stop with Ctrl+C after testing.
docker run --rm --publish 127.0.0.1:18080:8080 checkout-demo:lab-local
```

In a **second terminal**:

```bash
curl --fail --show-error http://127.0.0.1:18080/
```

When the response contains `Container image laboratory`, you have verified **the container runs locally**. It has not yet been published to Bitbucket. Never treat this demo server as hardened for public Internet or non-lab use.

## 8. Build, Tag, Push, and Pull via `crg.apkg.io`

Prerequisites: package **`checkout-demo`** has been created and linked to `checkout-api` in workspace `acme-eng`; the logged-in local account holds **repo Write** and a Packages token with write scope.

### 8.1. Tagging with Full Hostname and Workspace

```bash
# Example names; replace with your actual workspace slug/package.
WORKSPACE="acme-eng"
PACKAGE="checkout-demo"
TAG="lab-001"
REF="crg.apkg.io/$WORKSPACE/$PACKAGE:$TAG"

# Tag the locally built image.
docker tag checkout-demo:lab-local "$REF"
docker image ls
```

Never run just `docker push checkout-demo:lab-local`: Docker may interpret that as a namespace on another default registry instead of Bitbucket Packages. Bitbucket's registry **requires `crg.apkg.io` and the workspace slug** in the reference.

### 8.2. Push

```bash
docker push "$REF"
```

When successful, Docker pushes manifest and layers to the registry. If the package hasn't been created, workspace/package is wrong, scope is missing, or repo Write is missing, the push will be rejected. **Never elevate all permissions to Admin just to bypass 403**; diagnose which layer is missing first.

### 8.3. Viewing in the Bitbucket UI

1. Go to **Packages** at the workspace, project, or repository level.
2. Select package `checkout-demo`.
3. Inspect **tags** and select `lab-001`.
4. Note the image digest, size info, and provenance metadata if present.
5. For images published with **native Bitbucket Pipelines authentication**, the tag detail page can show a **link to the pipeline run** that published it.

After pushing, the UI may take a short moment to display the image; do not assume the push failed simply because the UI hasn't updated instantaneously.

### 8.4. Pulling and Running from Another Machine/Daemon

On another machine, log into `crg.apkg.io` with a credential holding only **Read** and matching package access:

```bash
docker pull crg.apkg.io/acme-eng/checkout-demo:lab-001
docker image inspect crg.apkg.io/acme-eng/checkout-demo:lab-001
docker run --rm --publish 127.0.0.1:18080:8080 \
  crg.apkg.io/acme-eng/checkout-demo:lab-001
```

To verify downloading genuinely came from the registry, run on a **clean machine/daemon** or verify the pulled digest; if the local machine already had the image, `docker run` does not prove it pulled from Bitbucket. Afterward, stop the container and run `docker logout crg.apkg.io` on shared devices.

### 8.5. Retrieving Digests and Pinning Versions

Instead of deploying solely by mutable tags, retrieve the **actual digest** from the Packages UI or an authenticated registry tool. One local inspection method after `docker pull`:

```bash
docker image inspect \
  crg.apkg.io/acme-eng/checkout-demo:lab-001 \
  --format '{{json .RepoDigests}}'
```

If the daemon does not return the expected digest list, inspect manifest/digest details in the Packages UI or a supporting Docker tool; **never infer a registry digest from a Docker image ID**. Release manifests should store a complete reference:

```text
crg.apkg.io/acme-eng/checkout-demo@sha256:<actual-digest-from-registry>
```

`sha256:<actual-digest-from-registry>` is explanatory notation only—**not runnable as a literal image reference**.

## 9. Auto-Publishing with Bitbucket Pipelines Native Credentials

Bitbucket Pipelines automatically injects into each step:

- `BITBUCKET_PACKAGES_USERNAME`: login username **for Pipelines**.
- `BITBUCKET_PACKAGES_TOKEN`: Packages login token **for the pipeline step**.
- `BITBUCKET_WORKSPACE`: current workspace.
- `BITBUCKET_COMMIT`: commit SHA.
- `BITBUCKET_BUILD_NUMBER`: build number.

Key advantage: these two Packages username/token variables **eliminate creating personal API tokens and storing them in Repository variables**. Atlassian scopes them to the **repository running the pipeline**, so they work only for packages **linked to that exact repository**. These credentials are not workspace-wide tokens.

### 9.1. Illustrative `bitbucket-pipelines.yml`

Assumes the repository has `Dockerfile` and `index.html` at the root, package `checkout-demo` is pre-created, and Pipelines is enabled. In practice, test in a sandbox or controlled release branch first; never enable auto-push on unreviewed PRs.

```yaml
image: atlassian/default-image:5

pipelines:
  branches:
    main:
      - step:
          name: Validate Docker image inputs
          script:
            - test -f Dockerfile
            - test -f index.html

      - step:
          name: Build and publish image to Bitbucket Packages
          services:
            - docker
          script:
            - test -n "$BITBUCKET_PACKAGES_USERNAME"
            - test -n "$BITBUCKET_PACKAGES_TOKEN"
            - 'export IMAGE="crg.apkg.io/$BITBUCKET_WORKSPACE/checkout-demo"'
            - 'export SHORT_SHA="$(printf "%s" "$BITBUCKET_COMMIT" | cut -c1-12)"'
            - 'export TAG="git-$SHORT_SHA-b$BITBUCKET_BUILD_NUMBER"'
            - 'printf "%s" "$BITBUCKET_PACKAGES_TOKEN" | docker login crg.apkg.io --username "$BITBUCKET_PACKAGES_USERNAME" --password-stdin'
            - 'docker build --tag "$IMAGE:$TAG" .'
            - 'docker push "$IMAGE:$TAG"'
            - 'echo "Published $IMAGE:$TAG"'
```

**Why does this YAML have two steps?** The first validates inputs; the second uses the Docker daemon to build/push. A Docker image built **exists only within the step** where it was built; you cannot build in step 1 and expect the daemon/containers to persist across steps.

**Why use `git-<sha>-b<build-number>`?** Tying the tag to SHA and build run avoids rerun collisions and improves traceability over `latest`; if the workspace enforces immutable tags, pushing an already-existing tag fails. Tags alone still do not guarantee release readiness: record the digest after pushing.

**Why `services: - docker`?** The build environment image contains only the Docker CLI and toolchain; `docker build` needs a running daemon/service to connect to. Do not attach the Docker service to steps that don't use Docker.

**Why `--password-stdin`?** While some Atlassian examples show `docker login ... -p ...`, that risks exposing secrets in command lines/logs. Feeding the token via stdin is safer for automation.

### 9.2. Where Should Publishing Be Triggered?

| Event | Recommendation | Reason |
| --- | --- | --- |
| Push from unreviewed feature branch | Run tests; avoid publishing with shared Write rights if unnecessary. | Prevents untrusted code from creating official tags. |
| PR opened/updated | Run tests and smoke Docker builds **without necessarily pushing**. | Provides CI checks for reviews and merge checks. |
| Merge to protected `main` | May publish `git-...` tag after tests pass. | Tied to reviewed commits. |
| Git release tag `vX.Y.Z` | May publish versioned images under immutable policies. | Reproducibility and release governance. |
| Staging/Production deployment | **Pull/promote the already-published digest**; never rebuild. | Avoids running a different image than what was approved. |

Recommended flow: PR tests → review/merge checks → merge to protected main → build/publish → scan/sign/record digest → approve deploy → pull **exact digest** across environments.

## 10. Replacing Docker CLI with the Bitbucket Packages Pipe

Atlassian provides the **`atlassian/bbc-packages-push-container-image`** pipe to push images to Bitbucket Packages. Current documentation shows version `1.0.7`:

```yaml
image: atlassian/default-image:5

pipelines:
  custom:
    publish-package-demo:
      - step:
          name: Publish with Bitbucket Packages pipe
          services:
            - docker
          script:
            - docker build --tag checkout-demo:latest .
            - pipe: atlassian/bbc-packages-push-container-image:1.0.7
              variables:
                IMAGE_NAME: "checkout-demo"
```

**Before running:** create package `checkout-demo` linked to the pipeline's repository; sign in as an authorized Bitbucket user to trigger; ensure a valid `Dockerfile` exists. The pipe handles **native Pipelines authentication** and publishing per that pipe version's contract. Check the pipe documentation at implementation time for supported tag, image name, and registry target parameters.

**Avoid unintentionally mixing both publishing methods in the same step.** Choose **Docker CLI** for fine-grained control over tags/digests, scanning/signing, or custom logic; choose the **pipe** when its contract fits your needs and you want concise YAML. Never expect the pipe to auto-create packages or bypass repo permissions.

## 11. Consuming Published Images in CI, Docker, and Deployments

### 11.1. Pulling Inside a Bitbucket Pipelines Step

If the **same repository that published** wants to run or inspect an image, a step can use native credentials to `docker pull`:

```yaml
image: atlassian/default-image:5

pipelines:
  custom:
    inspect-published-image:
      - step:
          name: Pull an approved image
          services:
            - docker
          script:
            - 'test -n "$BITBUCKET_PACKAGES_TOKEN"'
            - 'printf "%s" "$BITBUCKET_PACKAGES_TOKEN" | docker login crg.apkg.io --username "$BITBUCKET_PACKAGES_USERNAME" --password-stdin'
            - 'docker pull crg.apkg.io/acme-eng/checkout-demo:lab-001'
            - 'docker image inspect crg.apkg.io/acme-eng/checkout-demo:lab-001'
```

**Prerequisites:** package `checkout-demo` is attached to the **repository running the pipeline**, the tag is published, and the runtime has a Docker daemon. This pipeline is **read-only** against the registry and image metadata and creates no deployment. Replace example names with your workspace/package/tag.

### 11.2. Using a Private Image as a Step's Build Image

Bitbucket Pipelines supports `image.name`, `image.username`, and `image.password` for private registries. That works differently from running `docker login` **inside `script`**:

```yaml
image:
  name: crg.apkg.io/acme-eng/ci-toolbox:v1.2.0
  username: $BITBUCKET_PACKAGES_USERNAME
  password: $BITBUCKET_PACKAGES_TOKEN

pipelines:
  default:
    - step:
        name: Run with approved CI toolbox
        script:
          - echo "Using a custom build image"
```

**Assumptions:** package `ci-toolbox` exists, its linked repository matches, and the Pipelines runtime supports pulling with these credentials. If the image is linked to a **different repository**, the current pipeline's native Packages credentials **have no cross-repo access** even within the same workspace; configure an appropriate Read principal and scoped secret if needed. Never hardcode literal tokens in YAML.

**Why isn't `docker login` inside `script` enough?** Pipelines must **pull the build image before the container and script start**. If the build image pull returns 401/403, the script never runs; access must be configured under **`image`** or the runtime's registry credentials mechanism.

### 11.3. Consuming Images Outside Bitbucket

A VM, developer laptop, Kubernetes cluster, or external deployment system can also pull private images **provided**:

- It has network/TLS connectivity to `crg.apkg.io`.
- It has valid Read credentials and a principal with package permissions.
- The runtime genuinely supports registry auth and Bitbucket-supported Docker/OCI formats.
- The image/architecture matches the target host (`linux/amd64`, `linux/arm64`, etc.).
- The environment enforces credential storage and rotation policies, without granting Write tokens to Read-only runtimes.

**Never place Pipelines' `BITBUCKET_PACKAGES_TOKEN` as a long-lived secret on Production hosts**: that token is bound to a pipeline step, not meant as a permanent host credential. Issue a dedicated API token with `read:package:bitbucket` or an organization-approved secret mechanism for the target runtime.

For Kubernetes, you can create an **`imagePullSecret`** using Kubernetes mechanisms, without committing Secret manifests containing Base64/tokens into Git. Manage secrets via a secret manager / External Secrets or controlled provisioning. Do not assume Bitbucket automatically injects Kubernetes cluster credentials.

### 11.4. Promoting an Image Across Test, Staging, and Production

```mermaid
flowchart LR
    A["Merge main<br/>commit C"]
    B["Pipelines build + scan"]
    C["Push crg.apkg.io/...:git-C-bN"]
    D["Record digest D in release record"]
    E["Test: pull @sha256:D"]
    F["Staging: pull @sha256:D"]
    G["Production: pull @sha256:D"]
    A --> B --> C --> D --> E --> F --> G
```

**Never rebuild an image per environment** and call them the same release. Base images, dependencies, or timestamps can drift. Capture the manifest digest after publishing, record the mapping **Git SHA → Pipelines build → image digest**, pull/deploy by digest, and enforce health checks and audits in every environment.

## 12. Immutable Tags: Protecting Release References from Overwrites

### 12.1. Tags Are Mutable by Default

Without a protection policy, anyone with Write can push a new image to an **existing tag**, such as `v1.8.0`. Two `docker pull ...:v1.8.0` runs at different times could fetch different images. For approved releases, this creates operational and traceability hazards.

Starting in 2026, Bitbucket Packages Container Registry supports **immutable tags**: workspace admins can protect **all tags** or **tags matching rules**. When a tag is protected:

- **The first push** succeeds.
- Subsequent pushes attempting to **overwrite** that tag are rejected.
- Non-workspace-admins **cannot delete** immutable tags; workspace-level admin deletion follows documented rules.
- Policies apply **workspace-wide**, not just to a single repository.

### 12.2. Enabling Rules in Workspace Settings

1. A **workspace admin** opens Settings → **Workspace settings**.
2. Go to **Packages → Container**.
3. Under **Immutable tags**, choose:
   - **No tags are protected**: default; tags can be overwritten.
   - **All tags are protected**: every tag becomes immutable after its first push.
   - **Some tags are protected**: only tags matching custom rules.
4. If choosing **Some**, add a **Rule name** and **RE2 regular expression**.
5. Use the **Pattern tester** with both tags that should and shouldn't match before clicking Save.
6. Assess impact on other repositories across the workspace.

Example pattern matching only 3-part SemVer release tags like `v1.2.3`:

```text
^v[0-9]+\.[0-9]+\.[0-9]+$

Protected:       v1.2.3, v10.20.30
Not matched:     latest, lab-001, v1.2.3-rc1
```

Per current docs, **Some tags** allows up to **7 custom rules per workspace**, each pattern up to **100 characters**, using **RE2** syntax. Do not assume advanced PCRE features are supported. Adding a rule later **can also protect already-existing tags**; check whether current publish pipelines rely on overwriting tags.

### 12.3. Immutable Tags and Digests Complement Each Other

| Mechanism | What It Protects | Limitations |
| --- | --- | --- |
| Unique tag `git-<sha>-b<build>` | Reduces collisions and aids build traceability. | Without locking, Write users can still overwrite the tag. |
| Immutable tag rule | Prevents overwriting protected published tags. | Rules can be changed by workspace admins; applies only to Bitbucket Packages registry. |
| Digest `@sha256:...` | Identifies exact manifest content pulled/deployed. | Must capture real digest; requires maintaining image retention/availability. |
| Scan/sign/SBOM + review | Checks supply-chain risks and build origin. | Not provided automatically by immutable tags; requires separate tools/policies. |

**Note on `latest`/`prod` patterns:** If your team plans to **move** a `prod` tag to each new release, enabling immutability on `prod` breaks that workflow. Rather than dropping protection, fix the design: use **immutable version tags and deploy by digest**, tracking "what each environment currently runs" in deployment metadata.

## 13. Security and Quality Checks Before Publishing Images

A registry is an artifact store, **not an automated test suite**. A successfully pushed image is not guaranteed to be vulnerability-free.

### 13.1. Build Input Controls

- Review Dockerfiles and dependencies in PRs; enforce deterministic CI per merge policies.
- Choose base images from trusted publishers, pinning versions/digests for reproducible builds; update and scan regularly.
- Use `.dockerignore` to exclude `.env`, Git secrets, unneeded `node_modules`, and private data from build contexts.
- Never use `ARG PASSWORD` or `RUN echo SECRET` where secrets end up in image layers/history.
- If builds need package-download tokens, use Docker BuildKit secret mounts or an approved secret provider rather than baking tokens into layers.
- Drop runtime privileges: non-root user, minimal capabilities, read-only filesystem where feasible.
- Run unit/integration tests and image smoke tests before official publishing.

### 13.2. Output Controls

- Scan for vulnerabilities and license/dependency risks using your organization's chosen tools.
- Generate an **SBOM** if required by policy; link it to artifact/build/digest.
- Sign images or generate attestations with organization-supported supply-chain tooling if required; **do not assume** Bitbucket Packages auto-signs/verifies images.
- Store provenance: commit SHA, PR, reviewer, Pipelines run, Dockerfile version, base image digest, release tag, and image digest.
- Never allow PR pipelines on untrusted code to publish official release tags.
- Separate **read-only** package access for runtimes from **write** access for publishers; rotate secrets and audit logs.

### 13.3. Recommended Workflow for the PAYMENTS Team

```text
PR branch
  -> lint / unit tests / Docker build smoke test (no release publish yet)
  -> review + merge checks
  -> merge to main
  -> Pipelines publishes unique tag
  -> image scan + record registry digest
  -> versioned immutable tag / release approval
  -> Test -> Staging -> Production using one digest
  -> monitor + rollback using traced artifacts
```

Never grant package deletion rights to a bot that only needs to push; never expose package secrets or broad Docker daemon access to PRs from forks or untrusted contributors.

## 14. Technical Limits, Cost, and Image Lifecycle Management

### 14.1. Bitbucket Container Registry Limits

Per current **Working with the container registry** documentation:

| Limit | Value / Mechanism | Design Impact |
| --- | --- | --- |
| Single image layer size | **Max 32 GB/layer**. | Shrink large layers; optimize build context. |
| Upload duration | **7-minute timeout limit**. | Heavy images/layers or slow uplinks fail; optimize Dockerfiles/network. |
| OCI Distribution API | **Not 100% compatible**: direct `DELETE` API and tags APIs unsupported. | Do not build cleanup scripts relying on unsupported REST/OCI calls. |
| Tag deletion permission | **Repository Write** subject to visibility/policy limits. | Do not grant whole-image deletion just to delete a tag. |
| Image/package deletion permission | **Repository Admin**. | Affects all tags/consumers; requires verification. |
| Storage reclamation | Deleting a tag **does not immediately reclaim space**; garbage collection is asynchronous. | Do not expect the usage meter to drop instantly after `Delete tag`. |

**Do not run `curl -X DELETE` against registry manifest/tag endpoints** to clean up, as Bitbucket docs state OCI direct DELETE/tags APIs are unsupported. Use the **Packages UI** and Atlassian-supported deletion workflows.

### 14.2. Deleting a Tag vs. Deleting a Package

1. **Delete tag:** Open Packages → image → tag → **More actions → Delete tag**, confirm; repo Write users can do this if not blocked by immutable tag policies.
2. **Delete image/package:** On the image/package list → **More actions → Delete image** and confirm; requires repo Admin. This makes **all tags** of the image unpullable, risking broken deployments/rollbacks.
3. When a tag is deleted, its manifest reference may disappear, while underlying blobs can still be referenced by other tags or await garbage collection.
4. Garbage collection runs asynchronously on events such as tag repushes, image deletions, or tag deletions, removing only truly unreferenced blobs.

Never delete deployed release tags just to save storage without checking active workloads and rollback needs. For immutable tags, only workspace admins can handle deletion where policy permits; enforce an approval workflow.

### 14.3. Packages Storage and Packages Network

Bitbucket meters usage across **two separate meters**:

- **Packages Storage:** volume of layers/blobs and packages stored in the registry.
- **Packages Network:** package data **transferred out (egress)** when users or CI/CD pull/install; frequent pulls increase network usage.

Standard/Premium plans include baseline allowances per policy; overages may incur charges. Atlassian billing docs currently list overage rates of **$0.35/GB/month storage** and **$0.70/GB network**. **These are reference numbers from documentation checked in December 2026**, not guaranteed rates for every contract; consult your billing screen and current paid/annual pack terms.

Theoretical sizing example:

```text
10 image versions × 500 MB/version ≈ 5 GB stored
10 pulls of a 500 MB image ≈ 5 GB transferred out

Does not mean the bill equals exactly 5 GB + 5 GB:
shared layers, compression, caches, retained blobs, and
plan allowances affect actual metered usage.
```

Per 2026 billing guidance, workspaces/orgs can view usage in **Atlassian Administration → Usage → Meters** or **Workspace settings → Plans and billing** depending on billing migration stage. Monitor pipeline build minutes alongside package storage/egress.

### 14.4. How Deleting Repositories and Workspaces Affects Packages

Per Packages documentation:

- Deleting a **repository** makes linked packages inaccessible; data can remain in the system for **up to 30 days** and continue incurring storage charges during that window; image names may not be reusable during that time. To avoid charges, delete packages under proper workflow before deleting the repository.
- Deleting a **workspace** makes packages inaccessible; they may remain in the system up to 30 days, though documentation states **no storage charges apply** during this retention period.

Never use repository deletion as a routine registry cleanup method. If a package still serves real workloads, migrate dependencies or plan relocation **before** deleting the source repository.

## 15. Troubleshooting: Why Did Docker Push/Pull Fail?

| Symptom | Possible Cause | Check and Fix |
| --- | --- | --- |
| `docker login` returns 401/unauthorized. | Wrong/expired token, using Git username instead of email, or invalid scope. | Use **Atlassian email + API token** with right package scopes; rotate if needed. |
| Login succeeds yet `docker push` returns 403. | Missing `write:package:bitbucket` or principal lacks repo Write. | Check token scopes and linked repo permissions; do not blindly grant workspace Admin. |
| Cannot push a new image name. | **Did not Create Package** prior to pushing, or package name mismatch. | Repo Admin creates package in UI, links right repo, verifies name. |
| Registry returns `denied` using Pipelines credentials. | Package is not linked to the **repository running Pipelines**. | Native Packages credentials are repo-scoped; use separate Read/Write principal for justified cross-repo needs. |
| `docker pull` returns 401 despite Internal image. | Unauthenticated, token lacks Read, or principal is not a workspace member. | Log in; verify `read:package:bitbucket` and Internal membership. |
| Repo Read user cannot push. | Read only permits pulls, not publishing. | Grant repo Write if authorized; never grant repo Admin to build bots. |
| `docker push` goes to Docker Hub instead of Bitbucket. | Image reference missing `crg.apkg.io/<workspace>`. | Tag with full hostname/workspace/package before pushing. |
| `manifest unknown` or `not found` on pull. | Wrong tag/name, deleted tag, or never published. | Check Packages UI, tags, and digests. |
| UI does not show tag right after push. | UI sync delay. | Confirm Docker push exit code and recheck UI shortly after. |
| Rejected overwriting a release tag. | Workspace protects tag with an **immutable rule**. | Create a **new tag** for a new version; never arbitrarily disable protection. |
| `latest` tag changed unexpectedly. | Mutable tag was repushed. | Use immutable versioned tags/digests; audit Write access. |
| `Cannot connect to the Docker daemon` in CI. | Missing `services: - docker` or runtime lacks daemon. | Check Docker service/runner and Docker CLI in image. |
| Very slow image builds or upload timeout. | Large layers, slow network; registry has a **7-minute upload limit**. | Optimize Dockerfile, split layers, cache cleanly, check network. |
| Single layer rejected as too large. | Exceeds **32 GB/layer**. | Trim build context, use multi-stage builds and separate artifacts. |
| Generic OCI tool cannot delete manifest. | Registry lacks full direct `DELETE`/tags API support. | Use Packages UI / officially supported deletion methods. |
| Deleted tag yet storage usage didn't drop. | Blobs still referenced or garbage collection incomplete. | Check remaining tags and allow cleanup; don't assume deletion failed right away. |
| Pipelines using private base image gets 401 before script runs. | Build image is pulled **before script executes**; auth missing under `image`. | Configure `image.username/password` or supported auth mechanism. |
| Image pulls fine yet container fails to start. | Wrong architecture, startup command, port, or runtime requirements. | Check platform/manifest, logs, and local smoke test. |
| Kubernetes pull gets 401 though pipeline push worked. | Pipeline token doesn't automatically become a runtime `imagePullSecret`. | Provision a separate Read credential for the cluster and manage secrets securely. |
| Billing numbers climbing quickly. | Many tags/versions/layers and frequent pulls. | Review Storage/Network meters, retention, caching, and controlled cleanup. |

### 15.1. Five-Layer Diagnostic Order

1. **Reference:** Are hostname `crg.apkg.io`, workspace slug, package name, and tag/digest accurate?
2. **Package:** Was it created prior to pushing, which repository is linked, and is it Private or Internal?
3. **Identity:** Local API token or native Pipelines? Does it hold Read/Write scopes and actual repo role?
4. **Runtime:** Docker Engine/service, network, TLS, image architecture, build/push logs?
5. **Policy/usage:** Immutable tags, OCI/upload/layer limits, storage/billing, package lifecycle?

Never switch to public/Internal or grant Admin just to mask 401/403 errors. Identify the missing layer and grant least privilege.

## 16. Comprehensive Sandbox Repository Lab Exercise

### 16.1. Context and Inputs

The hypothetical `PAYMENTS` team has workspace `acme-eng`, repository `checkout-api`, and wants to test package `checkout-demo`. Practice in a **simulated/sandbox environment**, never publishing real code or using Production tokens.

**Preparation:**

1. Workspace has Bitbucket Cloud Standard/Premium with Packages enabled.
2. Instructor holds repo Admin to create **Private package `checkout-demo`** linked to the right repo.
3. Learner has Docker CLI + Engine and a package API token with appropriate scopes/permissions **only in sandbox**.
4. `Dockerfile`, `index.html`, and `.dockerignore` from Section 7 are committed to a test branch.
5. Team agrees on a unique new tag like `lab-20261215-001`, never touching `latest`/`prod` in real environments.

### 16.2. Execution Sequence

**Step 1 — Verify package.** Open Packages → `checkout-demo`, record workspace, linked repo, and Private mode. Users without repo Read cannot pull this package merely by knowing its name.

**Step 2 — Local build.** Run `docker build --tag checkout-demo:lab-local .` and `docker run` per Section 7. Record the HTML served at `http://127.0.0.1:18080`.

**Step 3 — Auth and push.** Create a properly scoped sandbox token, log in via `docker login`; tag with full path `crg.apkg.io/acme-eng/checkout-demo:lab-20261215-001` and push. Record HTTP/CLI status without logging secrets.

**Step 4 — Verify UI.** Select the newly pushed tag in Packages, recording the image digest and displayed metadata. Having no pipeline link when pushed from a local machine is normal.

**Step 5 — Pull with Read token.** On another Docker daemon or after logging out and back in with a **Read-only** token, pull and run the image. Verify the exact same HTML output and matching digest.

**Step 6 — Run Pipelines publisher in sandbox.** Only after review and package creation, run an appropriate pipeline using native Packages variables per Section 9 on an authorized branch/environment. Compare the commit/build tag and **pipeline link** in the UI.

**Step 7 — Negative Test.** In sandbox, attempt to push a new test tag using a **Read-only** token; expect rejection. Never use Production tokens or delete real packages.

**Step 8 — Evaluate immutable tags.** Ask a workspace admin to demonstrate or explain on an approved lab workspace testing pattern `v1.2.3`, comparing against unprotected lab tags. Never modify real workspace rules just for an exercise.

**Step 9 — Controlled cleanup.** After everyone finishes, decide which tags to keep/delete per owner and retention. Repo Write can delete tags per policy; never delete the entire package or break images serving other teams.

### 16.3. Evidence Matrix

| Case | Action | Expected Result |
| --- | --- | --- |
| P01 | Pre-create package linked to right repo. | Package appears in UI with Private access. |
| P02 | Docker build + local run. | Image builds cleanly; demo HTML served. |
| P03 | Scoped Atlassian token + repo Write pushes. | `docker push` succeeds; tag appears. |
| P04 | Read-only principal pulls. | `docker pull` succeeds without Write. |
| P05 | Read-only token tries pushing new tag. | Registry rejects; no new tag created. |
| P06 | Pipeline native credentials publish to repo-linked package. | Push succeeds; tag links to the run. |
| P07 | Native token from another repo targets Private package. | Rejected due to repository scope. |
| P08 | Tag matching immutable rule is repushed to overwrite. | Second push rejected; first push remains intact. |
| P09 | Pull using recorded digest. | Receives exact approved manifest/image. |
| P10 | Inspect Packages Storage/Network. | Knows where to view usage; avoids assuming free unlimited storage. |

**Passing criteria:** Learners can explain the distinction between source repo and package registry, create/push/pull permissions, image tags vs. digests, native Pipelines tokens vs. API tokens, and why push/read failures occur.

## 17. Pre-Release Image Publishing Checklist

**Registry and permissions:**

- [ ] Workspace is Standard/Premium, Packages available, and plan/billing verified.
- [ ] Container package was **pre-created by an Admin**, linked to the right repo and image name.
- [ ] **Private/Internal** mode matches actual need, with no accidental Internal exposure.
- [ ] Publishers hold repo Write and valid package Write scope if using API tokens.
- [ ] Staging/Production runners hold only package Read, without unneeded Write/Admin.
- [ ] Native Pipelines variables are used strictly for packages **linked to the same repository**; cross-repo uses valid Read auth.

**Image and integrity:**

- [ ] Dockerfile/build context reviewed; no secrets in layers/history.
- [ ] Builds/tests, dependency/vulnerability scans, and license checks pass per policy.
- [ ] Tag traces commit + build number; never rely on `latest` for releases.
- [ ] Workspace immutable tag rules protect required release names.
- [ ] Real image digest is recorded and used for deployments.
- [ ] Base image/architecture match targets and runtime is hardened.
- [ ] Same image digest is promoted across Test, Staging, and Production.

**Pipelines and operations:**

- [ ] `services: - docker` or suitable build runtime declared in publisher.
- [ ] Tokens passed safely via `--password-stdin`, never printed.
- [ ] Publisher runs only on controlled branches/tags after review/merge checks.
- [ ] Deploy scripts and image pulls include health checks, rollback plans, and audits.
- [ ] No unsupported OCI direct DELETE/tags APIs used; deletions follow UI/official workflows.
- [ ] Layer sizes, upload timeouts, and Storage/Network usage meters reviewed.
- [ ] Push/pull/negative tests executed in sandbox prior to granting Production permissions.

## 18. Self-Check Questions

**Q1.** What is the native container registry address for Bitbucket Packages?  
**A:** `crg.apkg.io`, combined with the workspace slug and package name.

**Q2.** Which Bitbucket Cloud plan does Bitbucket Packages Container Registry currently require?  
**A:** **Standard or Premium**, per current documentation; Free is not listed.

**Q3.** Can you `docker push` a new image without first creating the package in the Bitbucket UI?  
**A:** No under Atlassian's supported workflow: create the package first and link it to a repository.

**Q4.** Which repository role is required to create a package?  
**A:** **Admin** on the linked repository.

**Q5.** What can repo Write do with an image/package?  
**A:** Push images/tags and delete tags per policy; cannot by default delete the entire package.

**Q6.** Can repo Read push images?  
**A:** No. Read only permits pulling authorized packages.

**Q7.** How does Private differ from Internal?  
**A:** Private is limited to users with access to the linked repo; Internal lets workspace members read/pull packages without needing access to the source repo, still requiring auth.

**Q8.** Which Atlassian API token scope is needed to pull?  
**A:** `read:package:bitbucket` alongside matching repo/visibility permissions.

**Q9.** When pushing with an Atlassian API token, which scope is added?  
**A:** `write:package:bitbucket` plus Write permission on the linked repo.

**Q10.** For local Docker CLI login, what should you use as the username?  
**A:** The **Atlassian** account email that created the API token; the password is the API token.

**Q11.** Which native Packages variables are available in Bitbucket Pipelines?  
**A:** `BITBUCKET_PACKAGES_USERNAME` and `BITBUCKET_PACKAGES_TOKEN`.

**Q12.** Can repo A's native Pipelines token read a Private package linked to repo B?  
**A:** No; credentials belong to the **repository running the pipeline**, with no automatic cross-repo access.

**Q13.** Why prefer `--password-stdin` over `docker login -p TOKEN`?  
**A:** Avoids exposing the token as a CLI argument in logs/process listings; runners and environments must still be secured.

**Q14.** Are Docker image tags immutable by default?  
**A:** No; mutable by default and overwritable unless an immutable policy is enabled.

**Q15.** Who configures immutable tags and where?  
**A:** Workspace admin under **Workspace settings → Packages → Container**, choosing No/All/Some protected tags.

**Q16.** Why is deploying by digest more reliable than `latest`?  
**A:** A digest references specific manifest content, whereas a mutable tag can be repointed to another build.

**Q17.** What are the per-layer size and upload limits of the Bitbucket registry?  
**A:** **32 GB/layer** and **7 minutes/upload** per current documentation.

**Q18.** Can you use all OCI Distribution APIs to delete images/tags?  
**A:** No; the registry does not fully support direct `DELETE` and tags APIs, so use supported workflows.

**Q19.** After deleting an image tag, does storage drop immediately?  
**A:** Not guaranteed; blobs may still be referenced and garbage collection runs asynchronously.

**Q20.** Does a successful registry push prove Production deployment succeeded safely?  
**A:** No. You still need scans/tests, signed provenance if required by policy, release approval, digest-based deployment, health checks, and target monitoring.

## 19. Key Takeaways

**Bitbucket Packages Container Registry** hosts container images at **`crg.apkg.io/<workspace>/<package>`** and links each package to a repository to inherit permissions. **Admin pre-creates the package**, **Write pushes**, and **Read pulls**; Private is default, while Internal extends reads to workspace members without exposing source code or granting writes. Locally, use Atlassian API tokens with `read:package:bitbucket` and `write:package:bitbucket` scopes as needed; in Pipelines, prefer native `BITBUCKET_PACKAGES_USERNAME/TOKEN` for **same-repo** packages. For reliable releases, **build/test first, push traceable tags, record exact digests, protect immutable release tags, promote the same digest across environments, and verify health**. Monitor Storage/Network meters, respect OCI limits, and never mistake a successful push for a successful Production release.

### Official References

- [Atlassian — Set up and use packages](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/): Standard/Premium, Private/Internal, package API token scopes, native Pipelines credentials, and repo-inherited permissions.
- [Atlassian — Working with the container registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-container-registry/): creating packages before pushing, `crg.apkg.io` host, Docker CLI, Pipelines pipe, OCI/layer/upload limits, and garbage collection.
- [Atlassian — Set up and use immutable tags in the container registry](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-immutable-tags-in-the-container-registry/): workspace admin, No/All/Some protection, RE2 patterns, rule limits, and impact on tags.
- [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): `BITBUCKET_PACKAGES_USERNAME`/`BITBUCKET_PACKAGES_TOKEN` and secured variables.
- [Atlassian — Docker image options](https://support.atlassian.com/bitbucket-cloud/docs/docker-image-options/): private build images, image username/password, and runtime scope.
- [Atlassian — Run Docker commands in Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/run-docker-commands-in-bitbucket-pipelines/): Docker daemon/service and building containers in CI.
- [Atlassian — Manage your plan and billing](https://support.atlassian.com/bitbucket-cloud/docs/manage-your-plan-and-billing/): Packages Storage/Network meters, checking usage, and overages.
- [Atlassian — Simplify container management with Bitbucket Packages (GA, 03/12/2025)](https://www.atlassian.com/blog/bitbucket/bitbucket-packages-container-registry): GA background and source/CI/artifact integration.
- [Atlassian — Authenticate Bitbucket Packages with native Pipelines authentication](https://www.atlassian.com/blog/bitbucket/authenticate-bitbucket-packages-with-native-pipelines-authentication): automatic repo-scoped credentials and push example.
- [Atlassian — Prevent container image overwrites with immutable tags (04/06/2026)](https://www.atlassian.com/blog/bitbucket/prevent-container-image-overwrites-with-immutable-tags-in-bitbucket-packages): explanation of release tag protection.
