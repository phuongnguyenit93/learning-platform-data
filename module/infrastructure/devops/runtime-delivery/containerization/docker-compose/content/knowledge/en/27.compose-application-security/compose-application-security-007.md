# Choosing Trusted Image Sources and Checking Security Updates in Docker Compose

When building a multi-container application with Docker Compose, `compose.yaml` typically specifies images for the frontend, API, PostgreSQL, Redis, message broker, and testing tools. Each image bundles programs, libraries, system utilities, and metadata into the runtime environment. **Valid YAML and a `healthy` container do not prove an image is trustworthy or free of vulnerabilities.** If an image comes from the wrong publisher, uses a tag silently overwritten, or contains unpatched components, the entire stack can carry risk before serving a single request.

For example, `image: nginx:stable-alpine` and `image: random-account/nginx:stable-alpine` **do not share the same trust provenance**. Both may run Nginx and return HTTP 200, yet differ in repository, publisher, update process, and origin verifiability. Likewise, `stable-alpine` is a tag name **that can be updated to point to a new manifest**; an existing container created from an older image does not automatically switch when the registry updates.

This lesson belongs to the **Compose Application Security** chapter of the **DEVOPS_DOCKER_COMPOSE** module. You will learn to evaluate **image sources**, **versions/digests**, **provenance/signature evidence**, **SBOMs**, **CVE scan results**, and **update cadences**, then organize a repeatable Compose verification and update workflow. The lab uses two Docker Official Images to demonstrate inventorying, pulling, checking digests, running smoke tests, and confirming a running container actually uses the intended version.

> **Scope:** this is a supply-chain risk control guide for development, integration testing, and CI. No single badge, scanner, or tag guarantees an image is "100% secure." Scanning commands may require dedicated tools/permissions and CVE results change daily; this lesson avoids quoting unverified live CVE counts.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **Docker Official Images**, **Verified Publisher** images, **private registry** images, and images from unknown maintainers.
2. Verify registry, namespace, repository, publisher, and update workflows before introducing an image into Compose.
3. Explain the differences between **mutable tags**, **content-immutable image digests**, and **image IDs / container IDs**.
4. Inspect image metadata, check multi-architecture manifests, and record provenance of deployed images.
5. Distinguish **signatures/provenance**, **SBOMs**, and **vulnerability scanning**: they complement rather than replace each other.
6. Design a CVE evaluation policy based on severity, runtime exposure, available fixes, and remediation SLAs.
7. Execute the proper `pull → verify → scan → test → up/recreate → observe` workflow without confusing registry tag updates with live container updates.
8. Contrast `build:` services: updating base images and rebuilding differs from pulling prebuilt external images.
9. Combine Compose healthchecks, networks, secrets, and volumes to limit blast radius during updates.
10. Build an inventory and rollback checklist without accidentally deleting PostgreSQL, Redis, or RabbitMQ data.

**Practice requirements:** Docker Engine or Docker Desktop with Docker Compose plugin v2. The lab pulls `docker.io/library/nginx:stable-alpine` and `docker.io/library/alpine:3.22`. You can use cURL on the host for HTTP checks; without cURL, the smoke test container still verifies HTTP. Scanners such as Docker Scout or Trivy are **optional and not assumed preinstalled** on every machine.

## 2. Threat Model: Where Do Images Come From and What Do They Bring?

An image can introduce into a container:

- Base operating-system packages and native libraries.
- Runtimes such as Java, Python, Node.js, or .NET.
- Application-level dependencies: Python packages, npm modules, JAR files, third-party binaries.
- Startup scripts, entrypoints, healthchecks, and CLI tools.
- Default users, capabilities, and potentially leaked credentials if built improperly.
- Metadata on build sources, revisions, tags, and manifests—with or without attestations/signatures/SBOMs.

### 2.1. Risk Flow

```mermaid
flowchart LR
    S["Source code / dependencies"] --> B["Build image"]
    B --> R["Registry / publisher"]
    R --> P["Compose pull"]
    P --> C["Running container"]
    V["Scanner / SBOM / signature policy"] -. verifies .-> R
    V -. verifies .-> P
    C --> O["Application and data"]
```

Risks can enter at **every stage**:

| Stage | Illustrative Risk | Corresponding Control |
| --- | --- | --- |
| Choosing image name | Imposter repository or typosquatting | Verify registry/namespace/publisher from official docs |
| Building from source | Malicious dependency or token baked into layer | Dependency pinning, review, proper secrets, build provenance |
| Registry | Tag overwritten silently, compromised publisher account | Digest pinning, least-privilege publish rights, signatures and identity checks |
| Released image | OS/library CVEs, app exposing admin ports | SBOM, scanner, patching, exposure assessment |
| Runtime | High-privilege container, Docker socket or broad secret mounts | Restricted user/capabilities/networks/mounts, runtime monitoring |
| Updates | Pulled new image yet forgot to recreate container | `pull` + `up` + smoke/rollback workflow |
| Data | Running `down -v` for a "clean upgrade" and wiping DB | Separate container/image lifecycle from named volumes; backup before migration |

**Principle:** trusting an image source and scanning for vulnerabilities are **two independent problems**. An image from the right publisher can still carry CVEs, while a zero-CVE scan does not authenticate publisher identity.

## 3. Classifying Image Sources: Trust Is Not Just in the Name

### 3.1. Docker Official Images

Example:

```yaml
services:
  web:
    image: docker.io/library/nginx:stable-alpine

  db:
    image: docker.io/library/postgres:16-alpine
```

On Docker Hub, Official Images live under the `library/` namespace—for example, shorthand `nginx:stable-alpine` resolves in Docker Hub context to `docker.io/library/nginx:stable-alpine`.

Typical advantages:

- Clear repository identity distributed under the Docker Official Images program.
- Published image documentation, usage guides, and transparent maintenance processes.
- Multiple variants such as `alpine`, `slim`, or major/minor version tags.

However, **Official does not mean CVE-free**. Verify tags, update schedules, base OS, application versions, and support policies. Never trust an image solely because someone wrote "official" in an unverified description.

### 3.2. Verified Publishers and Vendor Images

Software vendors may hold Docker Hub **Verified Publisher** status or similar trusted-content badges on a registry. A verified publisher badge is a **publisher identity signal within that registry ecosystem**, not a guarantee that:

- Every release has been penetration-tested.
- Zero Critical/High vulnerabilities exist.
- Builds are bit-for-bit reproducible.
- Every image carries signatures or SBOMs.
- Tags remain immutable.

Always confirm namespace/repository names on the **vendor's own official website/documentation**, never relying purely on a familiar-sounding image name.

### 3.3. Private Registries and Organizational Mirrors

Illustrative example:

```yaml
services:
  api:
    image: registry.example.internal/platform/api:1.8.4
```

An internal registry helps control sources, push/pull access, scanned images, and approved releases. Yet it is only as trustworthy as organizational governance:

- Who can publish, overwrite, or delete tags?
- Where do registry mirrors fetch upstream images from?
- Are digests/signatures verified and scanned before import?
- Are retention, auditing, access policies, and rollback supported?
- Does the container runtime restrict execution to approved images?

**"Private" does not automatically mean "safe."** A misconfigured private registry or unverified mirror remains a risk.

### 3.4. Community / Unclear-Maintainer Repositories

Not every community image is malicious, yet sensitive services demand stronger evidence:

- Direct link from the product's official website to the image repository.
- Clear release cadence and security advisory handling.
- Auditable Dockerfile/build workflow traceable to source commits.
- Active support status of the base OS/runtime and version.
- Signatures, attestations, and SBOMs if provided.
- Maintainer responsiveness to vulnerability disclosures.

**Avoid red flags:** repositories named almost like official ones under odd namespaces; sparse images lacking maintainer details; stale `latest` tags; images demanding `privileged` or the Docker socket unnecessarily.

### 3.5. Source Selection Matrix for Common Services

| Service | Preferred Starting Source | Additional Checks |
| --- | --- | --- |
| PostgreSQL | Official / reputable DB vendor | Major version, minor patches, PGDATA path, migration/backup |
| Redis | Official / reputable vendor | Version, ACL/auth/TLS, persistence config, support lifecycle |
| RabbitMQ | Official / reputable vendor | Version, enabled plugins, Erlang runtime, upgrade/migration guide |
| Nginx | Official / reputable vendor | Stable/mainline branch, OS variant, needed modules |
| Internal API app | CI build from controlled repository | Base image, dependencies, provenance, SBOM, signature/digest |
| Test/migration tools | Verified publisher and pinned release | Privileges, DB/secret access; never run unknown images with high privileges |

**Do not assume "fewer packages guarantees security."** Minimal images shrink attack surface yet may lack shells, CA certs, or healthcheck tools; what matters is being **fit for purpose, maintained, verifiable, and patched promptly**.

## 4. Tag, Digest, and Image ID: Three Easily Confused Identifiers

An image reference can specify a tag or a digest.

```text
docker.io/library/nginx:stable-alpine
│         │       │     └── tag (can be updated by publisher)
│         │       └──────── repository
│         └──────────────── namespace
└────────────────────────── registry

docker.io/library/nginx@sha256:<verified-digest>
                       └── content/manifest digest
```

`<verified-digest>` above is a **placeholder**, not a runnable value until replaced by an actual verified digest.

### 4.1. Tags Are Mutable

```yaml
services:
  web:
    image: nginx:stable-alpine
```

A tag can point to a different manifest after a maintainer publishes an update. That helps distribute security fixes, yet hurts reproducibility:

- Two people pulling the same tag at **different times** may get different images.
- One CI runner using an old cache and another pulling fresh may run different versions despite identical YAML.
- `docker compose restart web` **does not swap the running container's image** when a registry tag moves.

Specific version tags like `1.2.3` narrow drift, yet **a tag remains a mutable pointer that can be retagged** if the registry/publisher permits. Never equate a version tag with immutability.

### 4.2. Digests Pin the Referenced Content

Example **showing structure only—not runnable with the placeholder**:

```yaml
services:
  web:
    image: "docker.io/library/nginx@sha256:<verified-manifest-or-index-digest>"
```

A `sha256:...` digest binds to the content of a manifest/image index. When using a valid digest and the registry serves matching content, deployments will not silently drift simply because a tag was updated.

**Tradeoff:** digest-pinned images **do not receive security patches automatically**. You need a workflow to discover new candidate digests, scan, test, and update Compose/lock files deliberately.

### 4.3. Image ID Is Not Container ID or Registry Digest

| Component | Example Form | Meaning |
| --- | --- | --- |
| Tag | `nginx:stable-alpine` | Mutable reference name in a registry |
| Manifest/index digest | `sha256:...` of registry manifest | Content-addressed key of pulled manifest/index |
| Local image ID | `sha256:...` in `docker image inspect .Id` | Local image config identifier, not container |
| Container ID | ID from `docker compose ps -q web` | Identifier of a created container |
| Container `.Image` | Image ID used by the container | Useful for before/after update comparisons |
| Container `.Config.Image` | Reference string at container creation | May stay an old tag string; proves nothing about current registry target |

Never use `docker inspect .Config.Image` to conclude a container runs a newly patched digest: the tag string stays identical even when underlying content changed.

### 4.4. Multi-Architecture Images: Know Which Digest You Inspect

A tag often points to a **multi-platform image index** referencing separate manifests for `linux/amd64`, `linux/arm64`, and others.

Inspect registry metadata:

```bash
docker buildx imagetools inspect docker.io/library/nginx:stable-alpine
```

This reveals the index/manifest digests and supported platforms if Docker Buildx is installed and the registry is reachable.

**Distinction:** the **image index** digest does not necessarily equal a single-platform manifest digest or the local image ID. When pinning references for multi-arch CI/deployments, know whether you are pinning the **index** or a **single-platform manifest**. Pinning a single-architecture manifest will fail on other architectures.

### 4.5. Deciding Between Tags and Digests

| Scenario | Typically Appropriate Approach |
| --- | --- |
| Learning labs or quick feature tests | Vetted version/branch tag, accepting mutability |
| CI testing compatibility with fresh patches | Scheduled pull of selected tag while recording actual digest |
| Releases requiring reproducibility and exact rollback | **Pin verified digest** with an active update policy |
| Multiple CPU architectures | Pin the appropriate index/manifests and test all platforms |
| Organization-built internal images | Publish immutable tags/digests with provenance/SBOM/signatures per policy |
| Needing regular security fixes | Automate proposing **new candidate digests**, then review/scan/test before rollout |

**Security is not "pin once and forget."** Immutability ensures reproducibility, yet still demands ongoing CVE checks and proactive digest upgrades.

## 5. Evidence to Check Beyond the Tag

To choose images on solid ground, never trust a single label.

### 5.1. Publisher Identity and Build Origin

Verify:

- Product website confirming exact registry/repository names.
- Source repository and release tags matching the product.
- Sensible Dockerfile/build workflow, avoiding fetching unverified binaries from unknown URLs.
- Revision/source metadata labels if present, remembering **build labels written by the author are not cryptographic proof**.
- Organizational image-approval chain: who can import, publish, or manage signing keys.

**Never treat download counts as verification.** Popular images can still contain CVEs or misconfigurations.

### 5.2. Image Signatures and Provenance

Digital signatures link an artifact/digest to a trusted key or identity **if** your verification policy checks the right key/identity and the registry provides matching signatures.

Illustrative **optional example—replace with real approved digest and public key**:

```bash
cosign verify \
  --key ./trusted-publisher.pub \
  registry.example.internal/platform/api@sha256:<verified-digest>
```

Never establish trust by downloading a public key from the same unauthenticated URL as the artifact under test. Also never assume every Docker Official Image has signatures compatible with that Cosign command.

With keyless signing/provenance, verify the **exact expected issuer/workflow/repository identity**, not merely that *some* valid signature exists. Details vary by registry, CI platform, and supply-chain policy.

**Distinguish:**

- **Signature:** was the artifact signed by a trusted identity/key?
- **Provenance/attestation:** **which process** built the artifact, from which source/revision/runner per signed metadata?
- **Policy:** does the organization **accept that identity, workflow, and digest**?

A valid signature alone does not prove dependencies are vulnerability-free.

### 5.3. SBOM: Software Bill of Materials

An **SBOM** lists packages/components and versions detectable in an image: OS libraries, runtimes, language packages, and dependency metadata.

SBOMs help you:

- Know which OpenSSL, glibc/musl, or Python/npm/JAR versions the image contains.
- Cross-reference advisories when new CVEs emerge.
- Diff components between an old digest and a candidate digest.
- Maintain an audit trail during supply-chain incident investigations.

However, SBOMs can **miss components**, especially statically linked binaries, manually copied files, or dependencies downloaded at container runtime. **Having an SBOM** does not mean it is complete, signed, or safe.

If Docker Scout CLI is available:

```bash
docker scout sbom docker.io/library/nginx:stable-alpine
```

This command is illustrative: availability depends on the Docker Scout plugin, plan/config, and registry access. Other organization-approved SBOM tools work too. **Do not require every lab machine to install scanners just to verify Compose behavior.**

## 6. Vulnerability Scanning: How to Read Results

Vulnerability scanners typically match image packages/versions against advisory databases. Findings change whenever new CVEs are published or fixes ship, **even when the image digest has not changed**.

### 6.1. Scanning with Organizational Tools

Docker Scout example, if CLI/plugin is available:

```bash
docker scout cves docker.io/library/nginx:stable-alpine
```

Trivy example, if Trivy CLI is installed and permitted:

```bash
trivy image docker.io/library/nginx:stable-alpine
```

An illustrative **CI policy gate** failing non-zero when issues exceed a threshold:

```bash
# Run only when Trivy is installed and gate rules are approved.
trivy image \
  --severity HIGH,CRITICAL \
  --exit-code 1 \
  docker.io/library/nginx:stable-alpine
```

**Warning:** examples show tags for readability. In strict release pipelines, **scan the exact digest slated for deployment**, avoiding tag drift between scan time and deploy time. Never copy a scanner command and declare "compliant" without knowing scanner version, advisory database freshness, scope, and exception rules.

### 6.2. Reading CVEs in Context

| Scanner Data | Question to Answer |
| --- | --- |
| CVE/advisory ID | Which package/component does it affect? |
| Severity/CVSS | Does it match organizational priority tiers? |
| Affected version | Does the installed package fall in the vulnerable range? |
| Fixed version | Is a patch out? Must we upgrade a package, base image, or runtime? |
| Installed path/layer | Is the component present at runtime or only in a build stage? |
| Exploitability/exposure | Is the code reachable and exposed on this service's attack surface? |
| Image digest/platform | Does the scan match the exact digest and OS/CPU being deployed? |
| False positive/exception | Is there documented justification and an expiration date for any waiver? |

### 6.3. Do Not Triage Solely by Raw CVE Counts

An image with many Low CVEs is not necessarily higher priority than one with a single remotely exploitable Critical CVE over the Internet. Conversely, zero findings **does not prove code is vulnerability-free**: scanners can miss packages or lack fresh advisories.

A sound decision considers:

1. **Severity and practical exploitability**, including service exposure.
2. **Available fixes** and vendor-supported branches.
3. **Remediation timelines** under organizational policy.
4. **Operational impact** of upgrading (schema, API compatibility, performance).
5. **Documented exception evidence** if temporarily accepting risk.
6. **Scan date and digest/platform** for traceability.

### 6.4. Sample Update Tracking Ledger

| Service | Current Image Ref | Deployed Digest | Scan Date | Risks to Address | Candidate Digest | Test Status |
| --- | --- | --- | --- | --- | --- | --- |
| `frontend` | `nginx:<tag>` | `sha256:<current>` | Scan run date | Advisories if any | `sha256:<candidate>` | pending |
| `api` | `registry/team/api:<tag>` | `sha256:<current>` | Scan run date | Runtime/app dependencies | `sha256:<candidate>` | pending |
| `db` | `postgres:<tag>` | `sha256:<current>` | Scan run date | DB/OS CVEs | `sha256:<candidate>` | needs migration check |
| `queue` | `rabbitmq:<tag>` | `sha256:<current>` | Scan run date | Broker/runtime plugins | `sha256:<candidate>` | needs broker check |

Values in this table are **placeholders**, not real advisories or digests. The goal is an auditable review process, not fabricated current data.

## 7. Update Workflow: Registry, Local Image, and Running Container

These three states do not stay automatically synchronized:

```mermaid
flowchart TD
    R["Registry: tag points to current manifest"] -->|"docker compose pull"| L["Image pulled into Docker Engine"]
    L -->|"docker compose up -d"| C["New container created/recreated"]
    C --> T["Healthcheck + smoke/integration tests"]
    T -->|"PASS"| A["Record digest + monitor"]
    T -->|"FAIL"| B["Roll back digest/image + recover if needed"]
```

### 7.1. `docker compose pull` Updates Only the Local Image

```bash
docker compose pull web
```

This pulls the image for `web` into the local image store per the declared reference. **It does not replace the running container.** The existing container continues using its old image ID even after the local tag moves.

Apply the update with:

```bash
docker compose up -d web
```

Compose compares state/configuration and normally recreates the container when the image changed. To test forced recreation in a lab, `--force-recreate` can be used after checking impact, though it should not be the blind default for stateful services.

### 7.2. `restart` Does Not Pick Up a New Image

```bash
# Not an image update command:
docker compose restart web
```

`restart` simply restarts the existing container; it does not swap the underlying image for a newly pulled tag. Updating versions requires pulling/building the new image and **recreating** the service.

### 7.3. Digest Pinning Requires Intentional Reference Updates

If Compose uses:

```yaml
services:
  web:
    image: "docker.io/library/nginx@sha256:<approved-digest>"
```

then `docker compose pull` fetches **that exact pinned digest**, never jumping automatically to a newer patch. The update flow is: find a **candidate digest** from a trusted source → verify → scan → test → edit Compose/policy → `up` to apply the new digest.

### 7.4. `build:` Services Follow a Separate Update Path

For a custom-built API image:

```yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    image: registry.example.internal/team/api:1.8.4
```

Separate two types of updates:

- **Base image in Dockerfile** updates by changing its tag/digest or pulling a newer base, then **rebuilding**. Running `docker compose pull api` does not rebuild source code.
- **Registry-published image** can be pulled, yet if you rebuild locally, the resulting artifact depends on your build/`up` workflow and tags.

When **Dockerfile and source actually exist**:

```bash
docker compose build --pull api
docker compose up -d api
```

`build --pull` attempts to fetch a newer base image if available, yet if the Dockerfile **pins an old digest**, `build --pull` **does not rewrite that digest in the Dockerfile**. Controlled upgrades require updating the pin. For strict reproducibility, record the built/pushed image digest and deploy that exact reference.

**Do not overuse `--no-cache`.** Rebuilding without cache helps debug build inputs, yet does not magically patch vulnerabilities if base images or dependencies remain old or pinned.

### 7.5. Caution with Auto-Updating Tags

Some Compose setups or pipelines configure pull policies to always check for newer images. That reduces stale caches in learning environments, yet for reviewed releases, **auto-pulling mutable tags straight into deployment** introduces drift and unvetted updates.

**Operational recommendation:** update via **approved candidate artifacts**, scan and run integration tests, record the digest, and deploy; automation should propose updates rather than silently swapping privileged images.

## 8. Combining Image Controls with Runtime Defenses

Trusted image sources do not remove the need for Compose hardening. Conversely, a low-privilege service can still be exploited through stale dependencies.

### 8.1. Complementary Defense Layers

| Layer | Compose / System Example | What It Does Not Replace |
| --- | --- | --- |
| Publisher selection | Approved registry/namespace | Does not replace CVE scanning |
| Digest pinning | `image: repo@sha256:...` | Does not apply patches automatically |
| Signatures/provenance | Verify builder identity and workflow | Does not replace app security testing |
| SBOM/scanning | Track packages and advisories | Does not guarantee signatures or runtime safety |
| Networking | Publish only frontend; internal DB | Does not replace auth/TLS |
| Runtime privileges | Non-root, drop capabilities, read-only mounts where compatible | Does not replace patching images |
| Secrets | Compose secrets or secret manager | Does not replace rotation or access scoping |
| Healthchecks | Verify readiness | Does not detect CVEs or verify provenance |
| Backups | Product-appropriate volume snapshots/backups | Does not replace patching and image rollbacks |

A Compose model to consider **when the application is compatible**:

```yaml
services:
  api:
    image: registry.example.internal/team/api:1.8.4
    read_only: true
    tmpfs:
      - /tmp
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
```

This is a **hardening pattern**, not a standalone runnable example (the private image is a placeholder). Some apps need writable caches, PID files, or runtime dirs, so verify compatibility before enabling `read_only`. Never treat this config as proof the image was scanned or signed.

### 8.2. Never Solve Update Permission Errors with Root or `privileged`

When upgrading an image causes file permission errors, **never "fix" it with `privileged: true`**, mounting the Docker socket, or running everything as root. Investigate UID/GID, filesystem ownership, volume permissions, and the new image's entrypoint behavior.

If an upgrade requires data path adjustments, test thoroughly on a staging/test volume first; **never delete volumes** just to make the app start cleanly.

## 9. Runnable Lab: Inventorying and Updating Two Explicitly Sourced Images

This lab tests an Nginx service with a static index page and an Alpine smoke-test container. Both use explicit `docker.io/library/...` names to clarify official Docker Hub provenance. The hands-on uses **tags** for easy pulling; the next section shows transitioning to digest pinning for releases.

### 9.1. Structure

Create a dedicated directory:

```text
trusted-image-lab/
├── compose.yaml
└── site/
    └── index.html
```

Create `site/index.html`:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Trusted image lab</title>
</head>
<body>
  <h1>trusted-image-lab</h1>
  <p>Inspecting image provenance, digests, and container lifecycle.</p>
</body>
</html>
```

A simple page with no tokens, cookies, or sensitive content.

### 9.2. Full `compose.yaml`

```yaml
name: trusted-image-lab

services:
  web:
    image: docker.io/library/nginx:stable-alpine
    ports:
      - "127.0.0.1:8088:80"
    volumes:
      - type: bind
        source: ./site/index.html
        target: /usr/share/nginx/html/index.html
        read_only: true
        bind:
          create_host_path: false
    healthcheck:
      test:
        - CMD-SHELL
        - "wget -q -O /dev/null http://127.0.0.1:80/ || exit 1"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s

  smoke:
    image: docker.io/library/alpine:3.22
    profiles: ["test"]
    depends_on:
      web:
        condition: service_healthy
    command:
      - sh
      - -ec
      - "wget -q -O - http://web:80/ | grep -F 'trusted-image-lab'"
```

**Why is this configuration security-conscious?**

- Both images specify **explicit registry/namespace**, making publisher verification clear instead of guessing shorthand names.
- Only `web` publishes a port, restricted to `127.0.0.1` on the host.
- The HTML file is a **read-only bind mount** containing no secrets.
- `bind.create_host_path: false` requires the input file to exist, catching mount-type errors if `index.html` was forgotten.
- `healthcheck` verifies Nginx serves HTTP internally—**it does not evaluate CVEs or signatures**.
- `smoke` uses profile `test`, invoked explicitly with `docker compose run --rm smoke` when needed.
- `web` and `smoke` share the project's default Docker network, so `smoke` reaches `web:80` **without a host port**.
- Alpine 3.22 is **an illustrative lab tag**, not a claim it is the latest or safest branch at any given date. In real work, verify active support and current patches.

### 9.3. Preflight and Image Inventory Before Running

Inside `trusted-image-lab`:

```bash
docker compose version
docker compose config --quiet
docker compose config --images
```

Inspect the declared references. Output can depend on active profiles, yet **you must audit both images in the YAML**, including optional profile services like `smoke`.

Cross-check against official Nginx and Docker Official Images documentation. Never pull lookalike `nginx` images from unknown namespaces just because a search snippet suggested one.

### 9.4. Intentional Pull and Metadata Inspection

```bash
docker compose pull web
docker image inspect docker.io/library/nginx:stable-alpine \
  --format '{{.Id}}'
docker image inspect docker.io/library/nginx:stable-alpine \
  --format '{{range .RepoDigests}}{{println .}}{{end}}'
```

In PowerShell, place each command on one line or use PowerShell line continuation rather than copying POSIX trailing `\` characters.

**Expected result:** the image exists locally, has an image ID, and usually one or more `RepoDigests`. No fixed digest is printed in this lesson because the registry may publish newer builds over time.

Next inspect registry manifest details:

```bash
docker buildx imagetools inspect docker.io/library/nginx:stable-alpine
```

**How to read it:**

1. Verify the actual repository belongs to `docker.io/library/nginx`.
2. Check the index/manifest digests and supported platforms.
3. Record the **actual digest/metadata at pull time**.
4. Do not confuse `.Id` with the registry manifest digest.
5. Do not treat `RepoDigests` as a publisher signature or CVE-free certification.

### 9.5. Scanning the Image Before Startup (Tool-Dependent)

If Docker Scout is available:

```bash
docker scout cves docker.io/library/nginx:stable-alpine
```

Or if your organization uses Trivy:

```bash
trivy image docker.io/library/nginx:stable-alpine
```

**Installing either tool is optional.** If no scanner is installed or authorized, record `SCAN=NOT_RUN` instead of claiming `NO_VULNERABILITIES`. The Compose lab still runs, while real-environment image promotion must follow team policy.

### 9.6. Starting the Service and Checking HTTP

```bash
docker compose up -d --wait web
docker compose ps
```

Expect `web` to become `healthy`. From the host:

```bash
curl -fsS http://127.0.0.1:8088/
```

Response includes:

```text
trusted-image-lab
```

On PowerShell where `curl` is an alias, use `curl.exe -fsS http://127.0.0.1:8088/`. If port 8088 is occupied, change the **host port** in `ports` and run `docker compose up -d web`; do not change Nginx's container port 80 without updating the healthcheck.

### 9.7. Smoke Test Using the Second Alpine Image

```bash
docker compose run --rm smoke
```

`smoke` requests `http://web:80/` over the **Docker network**, looks for the expected string, and exits `0` on success. On DNS errors, unhealthy Nginx, or wrong index content, the test exits non-zero.

With profiled services, targeting directly via `run --rm smoke` **differs** from enabling the whole `test` profile for `up`. No separate host port is needed for `smoke`.

### 9.8. Recording Which Image the Container Actually Runs

Retrieve the running container ID:

```bash
docker compose ps -q web
```

Substitute the **real ID** from above (do not type angle brackets):

```bash
docker inspect <WEB_CONTAINER_ID> \
  --format '{{.Config.Image}}'
docker inspect <WEB_CONTAINER_ID> \
  --format '{{.Image}}'
```

The first outputs the reference used when creating the container; the second outputs the **local image ID** the container runs. Record both before updating to maintain technical evidence.

**Attention:** scanning a freshly pulled tag and checking a container's image ID are separate steps. To guarantee the scanned artifact matches the deployed artifact, release pipelines should operate on an **approved digest**.

### 9.9. Simulating a Proper Update Cycle

Later, when the publisher releases a new build under the active tag:

```bash
# 1. Pull the registry reference for the specific service.
docker compose pull web

# 2. Re-inspect the newly pulled image ID and digests.
docker image inspect docker.io/library/nginx:stable-alpine \
  --format '{{.Id}}'

# 3. Scan/evaluate the candidate per policy before deploying.
#    Run your organization's approved scanner, if available.

# 4. Apply the candidate image once approved.
docker compose up -d web

# 5. Verify post-update.
docker compose ps
docker compose run --rm smoke
```

If the publisher **has not published a new image**, the image ID will remain identical—that is not an error. If a new build was pulled yet the container keeps the old image ID, check the `up` command, project name, targeted service, and recreate status.

**Never treat `docker compose restart web` as applying a new image.**

### 9.10. Cleaning Up the Lab Safely

```bash
docker compose down
```

The lab defines no named volumes, so `down -v` is unnecessary. In a real multi-tier stack, **never run `down -v` to update Nginx/API**, because that flag can erase PostgreSQL/Redis/RabbitMQ data stored in project named volumes.

## 10. Transitioning from Tags to Digest Pinning in Releases

After verifying provenance, scanning, running smoke/integration tests, and confirming the target index/manifest, update the service reference:

```yaml
services:
  web:
    # REPLACE placeholder with the actual verified digest.
    image: "docker.io/library/nginx@sha256:<verified-manifest-or-index-digest>"
```

This is a **non-runnable config pattern** while `<verified-manifest-or-index-digest>` remains a placeholder. Never invent hex strings or copy digests from different tags or platforms.

### 10.1. Recommended Workflow for an Image Update PR

1. **Detect candidate:** registry/vendor publishes a new tag/digest/patch.
2. **Verify provenance:** publisher and artifact match allowlist; verify signature/provenance if policy requires.
3. **Lock identifier:** record the candidate index/manifest digest for target architectures.
4. **SBOM + scan:** collect component inventory and advisories for **that exact candidate digest**.
5. **Assess changes:** release notes, breaking changes, OS/runtime changes, fixed or newly introduced CVEs.
6. **Update files:** update tag/digest in Compose or source Dockerfile/lock files.
7. **Test:** `config --quiet`, pull/build, startup health, API smoke, integration tests, and DB migration compatibility if applicable.
8. **Approve:** reviewers and CI record the verified digest.
9. **Deploy:** deploy the approved artifact and verify running container image ID/digest.
10. **Monitor + rollback:** inspect logs/metrics; on failure, revert to the prior digest per plan without deleting data.

### 10.2. Example Non-Sensitive Change Log

```text
Service: frontend
Source: docker.io/library/nginx
Previous digest: sha256:<old-digest>
Candidate digest: sha256:<new-digest>
Publisher/source verification: PASS
SBOM captured: YES
Vulnerability scan: PASS/APPROVED_EXCEPTION/FAIL
Platforms tested: linux/amd64, linux/arm64 (if required by app)
Smoke/integration test: PASS
Approved by: team/reviewer
Rollback reference: sha256:<old-digest>
```

All digests above are **placeholders**. Mark `PASS` only after real checks succeed; an unrun scanner must be recorded as `NOT_RUN`, never `PASS`.

### 10.3. Why Digests Aid Rollback, Yet Are Not Enough Alone

If a new image malfunctions, you can revert to a **previously reachable old digest** and recreate the container. However:

- The old image may have been purged by registry retention policies.
- The new release may have run **database schema migrations** incompatible with the older binary.
- Configs, secrets, or environment variables may have changed in the same release.
- Queue message formats or cache layouts may have changed.
- The older image may carry a known CVE, making rollback a **time-bounded security exception** rather than a permanent state.

Prepare rollback steps alongside update plans, including backup/restore and migration strategies when data is touched.

## 11. Real-World Scenarios for Multi-Tier Compose Apps

### 11.1. Updating Only the Nginx Frontend

In a stack with `frontend`, `api`, `db`, `cache`, and `queue`:

- Verify Nginx publisher/tag/digest.
- Scan the candidate image and confirm Nginx config compatibility.
- Pull the candidate image and recreate **frontend**.
- Test frontend → API proxy, static assets, HTTP headers, and TLS if present.
- Preserve DB/broker named volumes untouched.

There is no need to wipe databases or rebuild the API merely to patch a CVE in Nginx, unless shared dependencies require retesting.

### 11.2. Updating an Organization-Built API Image

Check **both the base image and the application**:

- Does the Dockerfile `FROM` pin a supported digest/branch?
- Are Python/npm/JAR dependencies locked to exact versions?
- Does the build workflow handle secrets safely without baking tokens into layers?
- Under what digest/immutable tag is the image published?
- Does your scanner detect application-level dependencies?
- Do healthchecks and integration tests match the updated API schema?
- Do signatures/provenance tie back to the approved workflow and commit?

An API rebuilt from old source on a newer base image may patch OS CVEs while retaining vulnerable app packages. **Never conflate those two updates into "everything is patched."**

### 11.3. Updating PostgreSQL, Redis, or RabbitMQ

Newer images can directly affect **data formats and compatibility**:

| Service | Things to Verify Beforehand |
| --- | --- |
| PostgreSQL | Major/minor versions, extension compatibility, PGDATA, migrations, backup/restore |
| Redis | RDB/AOF compatibility, client protocol, ACL/auth, persistence, cluster mode |
| RabbitMQ | Broker/Erlang version, plugins, queue types, data store, quorum migrations, rolling upgrade policy |

**Never swap tags and run `down -v` if the container fails to start.** Volumes hold persistent state; version upgrade errors must follow product-specific upgrade procedures with tested backups and rollback plans.

### 11.4. Updating Test Runner / Migration Tool Images

A profiled `test` image that runs rarely is still part of your supply chain. If it reads secrets or connects to databases with elevated privileges, publisher verification and version pinning matter even more.

Controls:

- Never let untrusted tools mount `/var/run/docker.sock`.
- Never pass production credentials to untrusted pull-request test jobs.
- Separate CI job project names to avoid volume/network collisions.
- Scan and audit images in profiles triggered by workflows—never skip them just because they do not run by default.

## 12. Integrating Image Checks Into CI Without Creating False Confidence

A realistic CI policy does more than "scan everything and fail on any CVE." It must specify **which artifact** is scanned and **which risk threshold** blocks release.

### 12.1. Recommended Check Flow

```mermaid
flowchart TD
    A["Propose new image/tag/digest"] --> B["Check publisher/allowlist"]
    B --> C["Verify signature/provenance if policy requires"]
    C --> D["Scan SBOM/CVEs for candidate digest"]
    D --> E{"Passes security policy?"}
    E -->|No| R["Block release or request time-bound exception"]
    E -->|Yes| F["Compose config + startup + integration test"]
    F --> G{"Tests PASS?"}
    G -->|No| H["Investigate / roll back candidate"]
    G -->|Yes| I["Approve + record digest + deploy"]
```

### 12.2. Sample Command Steps

Assuming the pipeline provides a managed scanner and **no sensitive credentials appear in output**:

```bash
# 1. Validate Compose model.
docker compose config --quiet

# 2. List images declared in the model.
docker compose config --images

# 3. Pull the approved service.
docker compose pull web

# 4. Verify registry metadata/digest per policy.
docker buildx imagetools inspect docker.io/library/nginx:stable-alpine

# 5. Scanner must target the exact selected reference/digest.
# trivy image --severity HIGH,CRITICAL --exit-code 1 <approved-ref>

# 6. Once security passes, bring up stack and run smoke test.
docker compose up -d --wait web
docker compose run --rm smoke

# 7. Clean up containers/networks of the disposable CI project.
docker compose down
```

**This is a workflow skeleton**, not a "certified" security pipeline because the scanner line is commented out and signature verification is omitted. In real CI, implement concrete checks with approved tools/policies and **fail closed** when mandatory evidence is missing.

### 12.3. Blocking Releases Properly

| Condition | Recommended Action |
| --- | --- |
| Repository not on allowlist | Block; verify origin first |
| Digest mismatches approved artifact | Block; investigate and pull exact reference |
| Required signature/identity check fails | Block; never bypass verification |
| Scanner fails to run | Record `NOT_RUN`; strict policies should block release |
| CVEs exceed threshold | Block or require exception with owner, rationale, and expiry date |
| No fix exists yet, low exposure/exploitability | Evaluate compensating controls; never assume harmless |
| Smoke/integration tests fail | Block; never deploy solely because scan PASSED |
| Patch requires DB major upgrade | Require separate migration, backup/restore, and rollback plan |

**Avoid TOCTOU** (*time-of-check to time-of-use*): scanning `:latest` at 09:00 and pulling `:latest` at 10:00 can yield two different artifacts. Pin and deploy the exact scanned digest.

### 12.4. Patch Check Cadence

Do not scan only on the day an image is built. When a new CVE is disclosed later, running images **can become vulnerable retroactively**.

Teams can organize checks:

- **On PRs changing images/bases/dependencies:** scan candidates.
- **On a recurring schedule:** re-scan currently deployed digests against updated advisory databases.
- **On critical advisories:** prioritize finding affected services and remediating.
- **Post-deploy:** log active digests and keep monitoring advisories.
- **Near upstream end-of-life:** plan branch migrations before security patches cease.

Exact SLAs follow organizational risk policy; no single deadline fits every app and every CVE.

## 13. Troubleshooting Image Selection and Security Updates

| Symptom | Possible Cause | Remediation |
| --- | --- | --- |
| `manifest unknown` on pull | Wrong tag, repository, or nonexistent digest | Verify registry/namespace and reference from official source |
| `pull access denied` / 401 | Private registry needs auth or lacks permission | Check pull scope and safe credentials; never paste tokens into logs |
| Image resembles official yet odd namespace | Typosquatting or unapproved mirror | Cross-check publisher on official docs/site |
| Same tag behaves differently across CI runs | Mutable tag, different cache/pull timestamps | Record digests; pin artifacts for release |
| `docker compose pull` got new build, container still old | Container not recreated after pull | Run `up -d SERVICE` and inspect container `.Image` |
| `docker compose restart` did not update | Restarts existing container | Pull/build then `up`/recreate |
| Digest pinned, missing new security patches | Fixed pin will not jump to newer digest | Evaluate/scan candidate digest and update Compose |
| Digest from ARM machine fails on AMD64 | Pinned single-platform manifest | Inspect index/manifest/platforms via `imagetools` |
| `docker scout` or `trivy` missing | Scanner not installed or unauthorized/unlicensed | Record `NOT_RUN`; use org-approved tooling |
| Scanner reports new CVEs vs. last week | Advisory database updated | Log scan date, digest, and triage real impact |
| Scan PASSES yet app fails at runtime | Scanning does not prove runtime compatibility | Run healthchecks, smoke/integration tests, and check logs |
| Signature verification fails | Wrong trusted identity/key, missing attestation, or wrong artifact | Check policy and key source; never disable verify lightly |
| Valid signature yet image has vulnerabilities | Signature authenticates origin/identity only | Still must scan and patch |
| SBOM misses an actual package | Tool failed detection or missing metadata | Supplement tooling and review build/source |
| Base image patched yet app still has CVEs | Application dependencies outdated | Update app deps, rebuild, scan app packages too |
| PostgreSQL upgrade fails to start DB | Incompatible major version/data format/extensions | Follow upgrade guide, back up; never delete PGDATA |
| Nginx healthcheck green yet API 502 | Frontend alive, upstream API/proxy failing | Check Nginx config, service DNS, API health/logs |
| Image runs as root after update | Entrypoint/user/permissions changed | Review runtime config; never use `privileged` as quick fix |
| CI leaks registry token in logs | Script prints URL/credentials/env | Revoke token, scrub logs, use credential stores/secrets properly |
| Cleanup destroys data | `down -v` erased named volume | Separate image lifecycle from data; restore backups per runbook |

### 13.1. Investigating When an Image Updates Yet the Container Does Not

Follow in order:

1. Verify working directory, project name, and Compose files used.
2. Run `docker compose config --quiet` to catch config errors.
3. Run `docker compose config --images` to see declared image references.
4. Pull the specific service/registry again if policy permits.
5. Inspect `docker image inspect` and `docker buildx imagetools inspect` without confusing `.Id` with digest.
6. Run `docker compose up -d SERVICE` to reconcile image/config with the container.
7. Get `docker compose ps -q SERVICE` and inspect `.Image` on the new container.
8. Run smoke/integration tests and monitor health/logs.
9. If broken, roll back to the **exact prior digest** per plan; never use `down -v`.

### 13.2. Never Print Sensitive Output When Asking for Support

Never share verbatim:

- Interpolated Docker configs containing passwords or API tokens.
- `docker inspect` output containing environment/secret metadata.
- `docker login` credentials or registry auth configurations.
- Build logs exposing tokens or misused secrets.
- Private signing keys.

Share only **non-sensitive** registry/repository names, digests, service names, error codes, health status, and scrubbed logs. If a credential ever leaked, revoke/rotate it at the issuer.

## 14. Scenario Exercises

### 14.1. Scenario A — Lookalike "Almost Official" Image

A PR changes:

```yaml
image: docker.io/library/nginx:stable-alpine
```

to:

```yaml
image: randomaccount/nginx:stable-alpine
```

PR rationale: "This image runs faster and works the same."

**Assessment:** demand proof of publisher, source, Dockerfile, provenance, SBOM, scan, runtime permissions, and justification for leaving the approved repo. **Working functionally is not proof of trustworthiness.** Without sufficient evidence, keep the approved source.

### 14.2. Scenario B — Security Fix Released, System Still Stale

Registry tag `nginx:stable-alpine` now points to a patched release; the host ran `docker compose pull web`. The operator ran only `docker compose restart web` and declared the system patched.

**Assessment:** incorrect. `pull` does not replace the container, and `restart` reboots the old container. Run `docker compose up -d web`, verify the container's image ID/digest, and retest.

### 14.3. Scenario C — Digest-Pinned Image Develops a CVE

An application used `image: repo@sha256:...` for six months. A scheduled scan discovers a newly disclosed CVE with an upstream fix.

**Assessment:** digest pinning ensures reproducibility, **not automatic patching**. Select a new candidate digest from a trusted publisher, verify/scan/test, and update the file to deploy.

### 14.4. Scenario D — Scanner Reports Zero CVEs

A scanner returns 0 findings for an image. Does that justify mounting the Docker socket and enabling `privileged: true`?

**Assessment:** no. Scanners do not evaluate runtime privileges or publisher identity. Docker socket and `privileged` access require separate review; most frontends/APIs never need them.

### 14.5. Scenario E — DB Upgrade Breaks on Old Volume/Schema

A new PostgreSQL major version refuses to open an older PGDATA directory. A teammate suggests `docker compose down -v`.

**Assessment:** reject on any data worth keeping. Check version compatibility, migration/backup procedures, and official upgrade guides. `down -v` wipes data rather than performing a proper migration.

## 15. Self-Check Questions and Answers

**Question 1.** Do two images named `nginx` under different namespaces necessarily share the same publisher?

**Answer:** No. Registry/namespace/repository form part of origin identity. Always confirm against the official publisher.

**Question 2.** Does a Docker Official Image guarantee zero CVEs?

**Answer:** No. Official status signals curated source/release processes, not immunity from vulnerabilities.

**Question 3.** How does Verified Publisher differ from an image signed with an organization-trusted key?

**Answer:** Verified Publisher reflects publisher identity in a registry program; a policy-verified signature binds an artifact/digest to a trusted cryptographic key/identity. The two are not equivalent.

**Question 4.** Why can `nginx:stable-alpine` produce two different images across two CI runs?

**Answer:** Mutable tags can point to a newer manifest between pulls, or runners may hold different local caches.

**Question 5.** What are the benefits and limits of digest pinning?

**Answer:** It pins the exact selected content/manifest for reproducibility and rollbacks, yet never pulls new security fixes automatically.

**Question 6.** Are the local image ID and registry manifest digest always the exact same string?

**Answer:** No. They identify different objects. Inspect platform/index/manifest and local metadata appropriately.

**Question 7.** Does `docker buildx imagetools inspect` verify image signatures?

**Answer:** No. It inspects registry manifest/platform metadata; signature/provenance verification requires dedicated policy checks.

**Question 8.** Does an SBOM replace vulnerability scanning?

**Answer:** No. An SBOM inventories components; scanners match versions against advisories and still have coverage/timing limits.

**Question 9.** Does a 0-finding scan prove an image is completely safe?

**Answer:** No. Advisories may not exist yet or scanners may miss packages/code paths; layered controls remain necessary.

**Question 10.** Does `docker compose pull web` replace a running `web` container?

**Answer:** No. It updates the local image store; `up`/recreation is required for the container to use the new image.

**Question 11.** Why isn't `docker compose restart web` an image update command?

**Answer:** It restarts the already-created container rather than recreating it from the newly pulled image.

**Question 12.** A Dockerfile pins `FROM base@sha256:...`. Does `docker compose build --pull api` upgrade the base to a patched digest?

**Answer:** No. Update the pinned base reference through review, then rebuild and test.

**Question 13.** Should you scan a tag in the morning and deploy that tag in the afternoon without pinning the digest?

**Answer:** No. The tag may move between check and deploy; scan and deploy the exact verified digest to prevent TOCTOU.

**Question 14.** Does updating a frontend image require `docker compose down -v`?

**Answer:** No. `down -v` can erase database/broker named volumes; scope frontend updates to that service and verify compatibility.

**Question 15.** An image has a valid signature yet contains an exploitable Critical CVE. Should it deploy just because signature verification passed?

**Answer:** No. Origin verification and CVE policy are distinct gates; releases must pass both per policy.

**Question 16.** If no scanner is installed, should status be recorded as `SCAN=PASS` or `SCAN=NOT_RUN`?

**Answer:** `NOT_RUN`. An unexecuted check cannot be reported as passing security requirements.

**Question 17.** Why check platforms when pinning multi-architecture images?

**Answer:** An index references manifests for multiple CPU/OS targets; pinning a single-platform manifest can fail on other architectures.

**Question 18.** An official image demands `privileged` mode to run—what should you do?

**Answer:** Investigate the underlying need, privilege scope, and privilege-reduction options. Official status does not legitimize overly broad runtime privileges.

**Question 19.** Why must test runner and migration job images also undergo provenance review?

**Answer:** They often receive DB connectivity, credentials, or privileged filesystem mounts despite not running continuously, making them key supply-chain links.

**Question 20.** Beyond CVE scanning, what must be checked before upgrading PostgreSQL or RabbitMQ?

**Answer:** Release notes, data compatibility, backups/restores, migrations, plugins, healthchecks, integration tests, and rollback strategy.

## 16. Image and Update Approval Checklist

### Source and Artifact

- [ ] Registry, namespace, and repository verified against official sources/allowlist.
- [ ] Publisher/maintainer identity and update cadence are clear.
- [ ] No signs of typosquatting or reliance on unclear-origin images.
- [ ] Used tag/version remains actively supported; `latest` is not treated as "newest and safest."
- [ ] Actual candidate digest and target platforms recorded.
- [ ] Image index digest, platform manifest digest, and local image ID distinguished properly.
- [ ] Signatures/provenance verified if required by org policy with trusted keys/identities.
- [ ] SBOM available or inventory generated, with coverage limits understood.

### Vulnerabilities and Upgrade Decisions

- [ ] Scanned on the **exact digest/platform** slated for deployment, noting scan date and tool version.
- [ ] CVE findings triaged by severity, exposure, and fixed versions.
- [ ] `0 CVEs` is not treated as proof of absolute safety.
- [ ] Unrun scanners recorded as `NOT_RUN`, never `PASS`.
- [ ] Security exceptions document owner, rationale, compensating controls, and expiration date.
- [ ] Release notes read and breaking changes identified.
- [ ] Custom-built images checked for both base OS and application dependencies.
- [ ] No secrets stored in Dockerfiles, image layers, or build logs.

### Compose, Testing, and Data

- [ ] `docker compose config --quiet` PASSES with exact deployment files and profiles.
- [ ] Image references in Compose match approved artifacts.
- [ ] `pull/build` and `up/recreate` executed in proper order; not just `restart`.
- [ ] Image ID of the **actually running** container verified post-deploy.
- [ ] Healthchecks and smoke/integration tests PASS after updating.
- [ ] Host ports, networks, user/capabilities, and mounts did not widen privileges unintentionally.
- [ ] Secrets use proper provisioning/rotation without printing credentials into `config`/logs.
- [ ] PostgreSQL/Redis/RabbitMQ volumes preserved on proper sources with backups where needed.
- [ ] `down -v` never used to apply an image update.
- [ ] Prior digest, rollback path, and migration strategy documented.
- [ ] Recurring re-scan scheduled for running digests as new advisories appear.

## 17. Summary

- **Trusted image sourcing** starts by verifying the registry, publisher, namespace, repository, and build/release pipeline. Official/Verified Publisher signals help yet never replace security evaluation.
- **Tags are mutable pointers**; **digests identify content** without fetching security fixes automatically. Regularly evaluate and test newer digests.
- **Image ID, container ID, and manifest digests differ**; for multi-platform images, select the right index or platform manifest.
- **Signatures/provenance**, **SBOMs**, and **vulnerability scanners** serve distinct roles; combining them forms a stronger verification chain.
- **Zero-CVE scan results do not certify absolute safety.** Factor in coverage, scan timestamp, advisories, and exploitability.
- **`docker compose pull` updates local images**, **`docker compose up -d` applies images/config to containers**, and **`restart` only reboots stale containers**.
- For custom-built images, update **base images and dependencies** and rebuild; pinned digests in Dockerfiles must be **updated deliberately**.
- **Image updates require compatibility and integration testing**, especially for stateful DBs/brokers.
- **Never delete named volumes to "fix an old image."** Data and images have independent lifecycles; rollbacks also need migration/backup planning.
- **CI should scan the exact deployed artifact, record digests, preserve policy evidence, and fail closed on missing required checks**, avoiding scanning one tag and deploying another.

### Official Documentation for Further Reading

- [Docker Docs — Docker Hub](https://docs.docker.com/docker-hub/)
- [Docker Docs — Docker Official Images](https://docs.docker.com/docker-hub/image-library/trusted-content/)
- [Docker Docs — Compose services: image](https://docs.docker.com/reference/compose-file/services/#image)
- [Docker Docs — docker compose pull](https://docs.docker.com/reference/cli/docker/compose/pull/)
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Docs — docker compose build](https://docs.docker.com/reference/cli/docker/compose/build/)
- [Docker Docs — docker buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/)
- [Docker Docs — Build best practices](https://docs.docker.com/build/building/best-practices/)
- [Docker Docs — Docker Scout](https://docs.docker.com/scout/)
- [Docker Docs — Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Sigstore — Cosign documentation](https://docs.sigstore.dev/cosign/)
- [Trivy — Container image scanning](https://trivy.dev/latest/docs/target/container_image/)

Choosing the right images is step one of supply-chain security. A trustworthy workflow explains **who published the image, which exact artifact was pulled and run, which components carry risk, which patches were tested, and how to revert safely if an incident occurs**. When assembling multi-container apps with Compose, apply these checks consistently across **every service**, including databases, caches, message brokers, and profiled test tools.
