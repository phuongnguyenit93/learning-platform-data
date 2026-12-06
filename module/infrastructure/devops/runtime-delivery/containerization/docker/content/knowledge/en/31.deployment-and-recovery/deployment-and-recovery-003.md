# Checking Digest and Configuration Before Creating a New Version

A Docker deployment is not merely changing `image: app:v1` to `image: app:v2` and running `docker compose up -d`. A tag name may have been pointed to another image; the image tested in CI may differ from what the server pulls; the production configuration file may be interpolated from a different `.env`; or an update intended to change only the image may accidentally alter ports, mount paths, database endpoints, and container permissions. When an incident occurs, rolling back the image also does not automatically revert data written by the new application under a different schema.

To create a **new release version** safely, you must check two independent yet related subjects:

1. **The immutable artifact:** image repository, digest, OS/CPU platforms, build provenance, signatures/attestations, SBOM, and tested status.
2. **The configuration that will actually run:** the Compose/service model after interpolation, selected image reference, environment variables, secrets, networks, ports, mounts/volumes, healthchecks, resource limits, restart policies, user, and access permissions.

In the Docker module (`DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`), this topic belongs to the **Deployment and Recovery** chapter and ties directly to Docker Engine, Dockerfile/BuildKit, Compose, supply-chain security, resource controls, and operational troubleshooting. Learners will build an evidence-based **pre-deployment gate**, know when to **halt deployment**, use digests for reproducible rollbacks, and verify that new containers actually run the approved artifact.

> **Safety scope:** The `inspect`, `config`, and registry check commands in this lesson are primarily read-only, though they may display internal information or access a remote registry. Commands such as `pull`, `up`, `create`, `service update`, `rollback`, or resource cleanup must only be executed on a **dedicated lab Docker Engine/VM** or an approved environment. Never mutate production tags, delete volumes, or run `prune` to "fix" preflight errors. Sample registry/digest names are **placeholders to replace with verified values**, not real images.

## 1. Preflight Is a Gate Before Rollout, Not Just a YAML Check

A sound verification workflow must answer six questions:

| Question | Required Evidence | When to Stop? |
| --- | --- | --- |
| **Right environment?** | Docker context, daemon/cluster, and Compose project | Wrong Docker context/project; uncertain which target will change |
| **Right image?** | Pipeline-issued repository + digest; artifact pullable by digest | Only a mutable tag is known; digest mismatches release record |
| **Right platform?** | `linux/amd64`, `linux/arm64`, or other target platforms | Artifact lacks a manifest compatible with node/Engine |
| **Right origin?** | Test gates, provenance/signatures, SBOM, policy scans | Untrusted publisher/identity or failed security policy |
| **Right configuration?** | Merged/interpolated Compose model; diff against approved baseline | Port/mount/secret/DB endpoint/permissions changed out of scope |
| **Recoverable?** | Previous digest, previous config, backup/restore test, migration plan | No data-compatible rollback path or unapproved destructive operation |

**If any mandatory condition is not met, the outcome must be NO-GO**, not deploy first and fix later. Conversely, a valid configuration and exact digest **do not automatically prove application readiness**; smoke tests, readiness/health metrics, and post-rollout observation are still required.

```mermaid
flowchart TD
    START["Propose new version release"] --> CONTEXT["1. Identify Docker context / project / owner"]
    CONTEXT --> DIGEST["2. Verify digest + platform"]
    DIGEST --> TRUST["3. Signature / provenance / tests / scans"]
    TRUST --> CONFIG["4. Resolved Compose config + diff"]
    CONFIG --> DATA["5. Volumes / migration / backup / rollback"]
    DATA --> GATE{"All policy gates PASS?"}
    GATE -->|"No"| HOLD["NO-GO: save evidence + fix root cause"]
    GATE -->|"Yes"| PLAN["6. Bounded rollout + monitoring"]
    PLAN --> VERIFY["Verify container image ID/digest<br/>health, logs, SLO"]
    VERIFY -->|"Fail"| RESTORE["Controlled rollback<br/>and separate data handling"]
    VERIFY -->|"Pass"| CLOSE["Log release record and close change"]
```

### 1.1. Distinguishing "Creating a New Version" from "Creating a New Container"

- **Creating a release artifact:** build/test image, push to registry, record digest and provenance. This is the **artifact version**.
- **Changing service configuration:** change image reference, env, networks, limits, secrets/mounts, or scaling. This is the **deployment configuration version**.
- **Recreating a container:** create a new runtime instance from the chosen image/config. This **replaces an instance**, not necessarily the artifact version.
- **Database migration:** alters **data schema/state**, with a lifecycle and rollback separate from the image.

A release record should link all four layers rather than just noting "deployed v2 successfully."

## 2. Tag, Digest, Image ID, and Multi-Platform Image Index

### 2.1. Tags Are Mutable Names

Image references take the form:

```text
registry.example.invalid/team/payments-api:2.7.0
registry.example.invalid/team/payments-api:stable
registry.example.invalid/team/payments-api@sha256:<64-hex-characters>
```

Of these three lines, the two with `:tag` are **labels** used by the registry to point to a manifest/index. A registry operator can push the tag again, or a pipeline can accidentally overwrite it if no immutable-tag policy is enforced. Thus tag `2.7.0` is convenient for humans, yet **not cryptographic proof that it still points to the exact tested bytes**.

A `sha256:...` digest is the **content hash of the referenced OCI/Docker manifest or image index**, selecting that exact artifact by content. However, **a valid digest does not prove the publisher is trusted**: anyone can compute a SHA-256 of a malicious image. Trusting the origin requires separate signature/attestation and policy checks.

### 2.2. Three Different Types of Identifiers

| Identifier | Example | What Does It Identify? |
| --- | --- | --- |
| **Tag** | `repo/api:2.7.0` | Registry alias; mutable unless locked |
| **Image index/manifest list digest** | `repo/api@sha256:<INDEX_HASH>` | List of manifests across platforms (possibly with attestations) |
| **Platform image manifest digest** | `repo/api@sha256:<AMD64_MANIFEST_HASH>` | One image manifest for a specific platform |
| **Local image ID** | `sha256:<CONFIG_HASH>` from `docker image inspect .Id` | Digest of the **image configuration object** in the image store |
| **Container .Image** | `sha256:<CONFIG_HASH>` from `docker inspect CONTAINER` | Image ID from which the container was created |

**Never mechanically compare an image ID to a registry manifest digest.** In many cases they are two **different hashes belonging to the same artifact**: the image ID hashes the config object, the manifest digest hashes the manifest, and the index digest hashes the manifest list. Map them properly via **registry reference, platform, manifest, and image configuration**.

### 2.3. Why Multi-Platform Images Have Multiple Digests

A tag `repo/api:2.7.0` may point to an **image index**:

```mermaid
flowchart TD
    TAG["repo/api:2.7.0<br/>Mutable tag"] --> IDX["OCI image index<br/>Digest I"]
    IDX --> AMD["linux/amd64 manifest<br/>Digest A"]
    IDX --> ARM["linux/arm64 manifest<br/>Digest B"]
    IDX -. "Attestation manifest<br/>publisher-dependent" .-> ATT["Provenance / SBOM"]
    AMD --> CONF1["Image config<br/>Image ID C"]
    ARM --> CONF2["Image config<br/>Image ID D"]
```

If CI approves **index digest I**, a `linux/amd64` node selects matching manifest A, while a `linux/arm64` node selects manifest B. Sharing the same index digest **does not mean** both nodes share the same local image ID. Conversely, pinning only the **amd64 child manifest A** means pulling that image on arm64 will not yield a matching artifact.

An image index can also contain `unknown/unknown` entries tied to attestations in some build outputs. **Do not count every manifest in an index as a runnable platform**; check the `platform.os` and `platform.architecture` fields.

### 2.4. Verification Rules

1. Obtain the digest from a **trusted release pipeline** after the image is pushed. Never pick an arbitrary tag from the Internet and assume its current digest is approved.
2. Determine whether the digest in the release record is an **index digest** or a **platform manifest digest**.
3. Verify the image includes platforms matching your target Docker hosts/Swarm nodes.
4. Bind tests, scans, and signatures to that exact artifact/digest; if source or tag is republished, require fresh release approval.
5. Use `repository@sha256:<DIGEST>` during deployment; keep tags as reference metadata if needed.

## 3. Commands to Verify Digests Before Pulling or Deploying

### 3.1. Identify the Right Docker Daemon and Registry Access

```bash
# Read-only in the current Docker context.
docker context show
docker context ls
docker version
docker info --format 'Server={{.ServerVersion}} OS={{.OSType}} Arch={{.Architecture}}'
```

Docker CLI can point to a remote Engine or a Docker Desktop VM. **Information from a local laptop does not prove deployment nodes use the same platform or credentials.** For private registries, confirm DNS/TLS, read-only pull permissions, and certificate trust on the host actually pulling the image.

### 3.2. Inspect an Image in the Registry Without Creating Containers

Assuming the pipeline supplied `APP_IMAGE_REF` as `registry.example.invalid/team/api@sha256:<APPROVED_DIGEST>`:

```bash
# APP_IMAGE_REF must come from an approved release record.
: "${APP_IMAGE_REF:?Digest-pinned image reference required}"

case "$APP_IMAGE_REF" in
  *@sha256:*) echo "Reference uses digest syntax" ;;
  *) echo "NO-GO: tag-only or missing digest" >&2; exit 1 ;;
esac

# Query registry manifest/index metadata; does not run any service.
docker buildx imagetools inspect "$APP_IMAGE_REF"
```

The shell `case` snippet **only performs a basic format check**; it does not verify SHA-256 length, origin, or signature. Real verification must compare the **full digest** against an approved release attestation; if fetching fails or the registry returns an auth error, treat it as NO-GO and investigate—**never fall back to `:latest`**.

`docker buildx imagetools inspect` queries **registry metadata** and can list child manifests/platforms; it does not validate runtime behavior, migrations, publisher signatures, or vulnerability policies.

### 3.3. Inspect Raw Manifest JSON for Platform Audits

```bash
# Output can be verbose; filter fields per authorized scope.
docker buildx imagetools inspect --raw "$APP_IMAGE_REF"
```

In the index JSON, inspect `.manifests[].platform.os`, `.manifests[].platform.architecture`, `.manifests[].digest`, and `.mediaType`. An image containing only `linux/amd64` cannot be treated as tested or approved for a `linux/arm64` fleet.

**Never invent a 64-character hex digest to test production.** Example SHA-256 strings only illustrate syntax; for lab exercises, use a public image and record its **actual digest at lab time** from a trusted source.

### 3.4. Inspect an Image Pulled to Docker Engine

Once authorized to pull a specific image, you can observe:

```bash
# Only on a lab/authorized Docker Engine; pull modifies the image store.
docker pull --platform linux/amd64 "$APP_IMAGE_REF"

# View image ID, OS/architecture, and recorded RepoDigests.
docker image inspect "$APP_IMAGE_REF" \
  --format 'ID={{.Id}} OS={{.Os}} ARCH={{.Architecture}}'
docker image inspect "$APP_IMAGE_REF" \
  --format '{{json .RepoDigests}}'
```

`RepoDigests` can be empty for locally built/tagged images or vary in representation depending on image store and pull operations. Never treat an empty `RepoDigests` field as proof an image was tampered with; trace the **build/pull path, registry digest, image ID, and container runtime**.

If the image is a multi-platform index, `--platform` must match the machine/runner under test; e.g., `linux/amd64` only validates that specific platform. Many environments require checking `linux/arm64` or each node's platform as well.

## 4. A Matching Digest Is Necessary, Not Sufficient: Signatures, Provenance, SBOM, and Tests

### 4.1. Digests Verify Integrity, Not Identity

A digest answers **"do the artifact bytes match the specified object?"** but does not answer **"who published the artifact, from which source was it built, which tests ran, and does it meet policy?"**.

| Evidence | What Does It Verify? | What Can You Not Conclude from It Alone? |
| --- | --- | --- |
| Image digest | Exact specified manifest/index content | Publisher/CI is trusted |
| Image signature | A policy-valid identity/key signed the artifact digest | Source code or runtime has no vulnerabilities |
| Provenance attestation | Build inputs, source revision, builder, workflow/materials per level | All scripts are safe or metadata wasn't forged without signer check |
| SBOM | Declared/detected components and packages | No hidden components or newly disclosed CVEs |
| Vulnerability scan | Findings against DB/policy at scan time | No new CVEs will ever emerge |
| Test results | Specific test suite passed on a specific artifact/environment | 100% parity with production |
| Release approval | An authorized principal approved version and config | Eliminates the need for monitoring/rollback |

Docker Buildx can generate provenance/SBOM attestations during builds; only when properly published/stored and **origin/identity verified** do attestations act as an effective gate. A matching `sha256` with a test report belonging to **another digest** must be treated as FAIL.

### 4.2. Release Evidence Chain

```mermaid
flowchart LR
    COMMIT["Git commit SHA + lockfiles"] --> BUILD["Trusted CI build"]
    BUILD --> IMG["Image index/manifest digest"]
    IMG --> TEST["Unit/integration/smoke<br/>same digest & platform"]
    IMG --> SBOM["SBOM + vulnerability policy"]
    IMG --> SIGN["Signature + provenance<br/>identity verified"]
    TEST --> APPROVE["Release record<br/>go/no-go"]
    SBOM --> APPROVE
    SIGN --> APPROVE
    APPROVE --> PIN["Deploy repo@sha256:..."]
```

**Verify in the right order:** first capture the digest from the trusted build, attach all evidence to that digest, and then select that same digest for deployment. If starting from a tag, resolve the tag to its digest, compare against release approval, and freeze the ref—never let the pipeline verify a tag only for the tag to move before pulling (TOCTOU).

### 4.3. Signatures and Attestations: Enforce Organizational Policy

Tools such as Sigstore Cosign, Notation, or registry/admission systems verify signatures against key/certificate identity and workflow constraints. Because trust roots differ, **never run `cosign verify` without `--key` or identity/issuer constraints and treat the output as full verification**.

A real policy defines allowed repositories, build workflow identities, OIDC issuers, signing keys/certificates, source refs, vulnerability thresholds, expiry/revocation, and exception approvers. Never weaken policy just to let a chosen digest pass a check.

## 5. Checking the Configuration Docker Compose Will Actually Use

The `compose.yaml` open in your editor **is not necessarily the final model**: Docker Compose merges multiple `-f` files, interpolates shell/`.env` variables, activates profiles, and expands shorthand syntax. `docker compose config` outputs the **parsed and resolved Compose model**, not the raw input file.

### 5.1. Read-Only Preflight Commands

```bash
# Example using two files in an authorized environment.
docker compose \
  -f compose.yaml -f compose.prod.yaml \
  --env-file ./config/release.env \
  -p payments-prod config --quiet

# List image names in the resolved model.
docker compose \
  -f compose.yaml -f compose.prod.yaml \
  --env-file ./config/release.env \
  -p payments-prod config --images

# Print configuration hashes per service as a diff signal.
docker compose \
  -f compose.yaml -f compose.prod.yaml \
  --env-file ./config/release.env \
  -p payments-prod config --hash
```

`compose.prod.yaml` and `config/release.env` are **examples**; they do not exist in the lab unless you create them. In production, use the **exact file set and project name CD will deploy**, never validating locally with one set of flags and deploying with another.

**Scope of each option:**

- `config -q`: parses/validates the model; **does not connect to containers, check DB readiness, or verify image signatures**.
- `config --images`: lists image references in the model, helping catch `:latest` or out-of-allowlist image repos.
- `config --hash`: prints service configuration hashes, useful for spotting drift **within the same Compose version and resolved inputs**; it is not a cryptographic signature guaranteeing deployment permission or image digest.
- `config --environment`: prints environment variables used for interpolation; **can expose sensitive values**, so never save raw output to public CI logs.
- `config --format json`: enables machine-readable policy checks, though JSON can still contain environment variables/secrets.

### 5.2. Locking Image Digests in Compose

Modern Docker Compose CLI supports:

```text
docker compose config --resolve-image-digests
docker compose config --lock-image-digests
```

- `--resolve-image-digests` resolves image tags in the model to digest-pinned references where possible, which may require registry access.
- `--lock-image-digests` generates **an override file containing image digests** for review and reuse in a release workflow.

**Caution:** Resolving a tag to a digest at preflight time **does not automatically make the discovered digest an approved artifact**. **Compare** it against the digest in the release record; if they differ, **NO-GO**. When using an override from `--lock-image-digests`, review its contents, control write/commit access, and ensure the **actual deploy step applies the same override**. Never overwrite running configurations outside change control.

### 5.3. Interpolation: One File, Multiple Outcomes

```yaml
services:
  api:
    image: "${IMAGE_REF:?Must supply an approved image}"
    environment:
      APP_ENV: "${APP_ENV:-staging}"
      LOG_LEVEL: "${LOG_LEVEL:-info}"
```

If CI's shell has `APP_ENV=production`, the output differs from a developer's laptop where `APP_ENV` is unset. In Docker Compose, interpolation sources follow documented precedence across shell env, `--env-file`, and `.env`—which **differs** from `environment` precedence when the container runs.

`${IMAGE_REF:?}` causes Compose to error out if missing or empty; this is a helpful **configuration guard** against falling back to `:latest`. However, it **does not** verify that the supplied string is an approved digest; CI must check that separately.

### 5.4. Do Not Confuse `.env` Interpolation with Runtime Secrets

- `.env` or `--env-file` feeds Compose interpolation and **is not a secret store**.
- `services.api.env_file` injects variables into the **container's runtime environment**; secrets can appear in process/container metadata and logs depending on usage.
- `services.api.secrets` provides runtime secrets per the Compose model, typically via file mounts; underlying files/envs still must be secured outside Compose.
- BuildKit `build.secrets` are for **image build time** and are not automatically exposed to runtime containers.

**Never print secrets in `docker compose config`, `docker inspect`, or CI failure reports.** When diffing configs, use redacted output comparing only keys, paths, booleans, or secret names, and store evidence in restricted locations.

## 6. Configuration Matrix Required Before Recreation

| Component | Baseline to Compare Against | What Can Happen If Wrong |
| --- | --- | --- |
| `image` / digest | Release record + registry/platform | Deploying a different image than tested |
| `platform` | Docker host architecture + manifest | Pull failure or wrong platform/incompatible binary |
| `environment`, `env_file` | Approved config variable schema | Wrong DB URL/feature flag, unintended debug mode |
| `secrets` / `configs` | Scope, owner, version, mount destination | Startup failure or credential leak via wrong path |
| `ports` / `expose` | Network/ingress contract, firewall | Accidental public exposure or host port collision |
| `networks` / aliases | DNS/ACL, external networks | App loses dependency access or widens trust boundary |
| `volumes` / `tmpfs` / bind | Backups, driver, source/destination, permissions | Obscuring image files, writing wrong data, losing state on recreate |
| `user`, `group_add` | File/volume permissions, threat model | Permission denied or unintended root execution |
| `read_only`, `cap_drop/add`, `privileged` | Security baseline | Reduced isolation, broader privileges than needed |
| `resources` / memory/cpus/pids | Capacity and measured sizing | OOM, CPU starvation, node overload |
| `healthcheck` | Startup/readiness contract, timeout/retries | False healthy or restart loops/lack of monitoring |
| `depends_on` | Startup order and health dependencies | Request errors during startup |
| `restart` / stop grace | SIGTERM shutdown, graceful drain, retries | Lost in-flight data or crash loops |
| `command` / `entrypoint` | Runtime contract and migration settings | Starting wrong command or skipping init logic |
| `profiles` / `scale` | Which services should run | Missing services or excess workloads |
| `labels` / release metadata | Owner, commit, ticket, environment | Loss of traceability/retention |

### 6.1. Ports: A Small Change Can Open an Attack Path

```yaml
services:
  api:
    ports:
      - "127.0.0.1:18080:8080"
```

Binding host `127.0.0.1` normally limits access to the host loopback, unlike publishing without a host IP, which can bind broadly depending on daemon/Compose config. Because Docker Desktop and host networking behave differently across environments, always verify actual firewall/proxy rules. Never shorten it to `18080:8080` without reviewing exposure scope.

Inside a Compose network, other services can call `http://api:8080` without publishing to the host. In production, verify ingress/reverse proxy/TLS and never confuse Dockerfile `EXPOSE` with publishing a port externally.

### 6.2. Mounts: Syntactically Valid Config Can Still Make Data "Disappear"

```yaml
services:
  api:
    volumes:
      - app-data:/var/lib/app
volumes:
  app-data:
```

At `/var/lib/app`, the **volume obscures any pre-existing content in the image** at that destination once mounted. If a new release writes to a new path or changes the volume name, operators may think "data was lost" when the app is simply pointing to a different volume.

Verify `source`, `target`, driver, external/managed ownership, access modes, permissions, and backups; never use `docker compose down -v` or `docker volume prune` to fix a config mistake before investigating.

### 6.3. Health, Readiness, and Resource Limits

`docker compose up --wait` waits for services to reach running/healthy per Compose's conditions, **not replacing business acceptance tests**. A `/health` endpoint returning HTTP 200 proves only whatever it is programmed to check. Beyond health, inspect startup logs, request success rates, latency, queue backlogs, DB migrations, and error budgets.

CPU/memory/PID limits must be validated on a matching target Engine; a syntactically valid limit below actual demand can trigger OOM post-release. Especially for stateful workloads, confirm stop grace periods, backups, and migrations before recreating containers.

## 7. Diffing New Configuration Against Running Configuration

A release may intentionally change the image while **forbidding changes to the DB endpoint or volume mounts**. Classify changes into **expected diffs** and **unexpected diffs**.

### 7.1. Two Different Comparisons

| Subject A | Subject B | Question |
| --- | --- | --- |
| Previous approved release manifest | Proposed approved release manifest | Which keys were approved to change? |
| New interpolated Compose model | Previous release's applied/recorded Compose model | What is the expected deployment config diff? |
| Desired new model | `docker inspect` of currently running containers | Is there drift from manual edits, overrides, or runtime divergence? |
| Currently running Image ID/digest | New approved digest | Which image is changing, and does the platform match? |
| Old migration/schema | Migration/schema compatible with new code | Can rolled-back code still read newly written data? |

Diffing two raw YAML files alone is insufficient if they are invoked with different `-f` flags, profiles, `--env-file` paths, or shell variables.

### 7.2. Inspecting Existing Containers on the Right Daemon

```bash
# Read-only; PROJECT/SERVICE are example placeholders.
docker compose -p PROJECT ps -a
CID="$(docker compose -p PROJECT ps -q SERVICE)"

docker inspect --format \
  'container={{.Id}} image_id={{.Image}} created={{.Created}} status={{.State.Status}}' \
  "$CID"
docker inspect --format '{{json .Mounts}}' "$CID"
docker inspect --format '{{json .HostConfig.PortBindings}}' "$CID"
```

`docker inspect` can expose raw environment variables and sensitive metadata; query specific fields rather than dumping full JSON into public CI logs.

**Comparing a container's image ID to a local tag's image ID** detects containers not yet recreated after a tag update. Still, never assume an image ID equals a registry digest; use the release record to tie pulled images to approved artifacts.

### 7.3. Configuration Hashes Are Not Security Signatures

```bash
docker compose -p PROJECT config --hash
```

A changed hash signals configuration drift worth investigating. However, it:

- Depends on the merged/interpolated config and CLI version/semantics.
- Does not verify image origin, signer identity, or vulnerability policy.
- Does not reflect external DB state, configs outside Compose, secret rotation, or volume data.
- Is not a backup/undo mechanism and does not verify container health.

Archive the approved release manifest, digest, and redacted diff instead of storing only a hash string.

## 8. Dedicated Lab: Checking Image ID and Compose Config Before Recreation

This lab illustrates **how to verify decisions**, without pretending a locally built image is a registry-signed artifact. It uses an authorized Docker Engine, Python's standard library, and a local image named `release-preflight-lab:local`. Registry digests are not used here; the subsequent production workflow section covers `repo@sha256:...`.

### 8.1. Create the Lab Directory and Dockerfile

In a fresh directory (containing no real data), create `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-alpine
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY app.py /app/app.py
USER 10001:10001
EXPOSE 8080
CMD ["python", "/app/app.py"]
```

Create `app.py`:

```python
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            code, body = 200, "ok\n"
        elif self.path == "/version":
            code = 200
            body = os.environ.get("APP_VERSION", "unset") + "\n"
        else:
            code, body = 404, "not found\n"
        raw = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

In this lab, `APP_VERSION` is **runtime configuration**, not an image hash. It helps observe the difference between a **running env value** and a **built image ID**, though an actor could set any version string; the version endpoint is supporting evidence, not a replacement for digests.

### 8.2. Create `compose.yaml` with an Image Ref Guard

```yaml
services:
  api:
    image: "${IMAGE_REF:?Must select explicit image}"
    environment:
      APP_ENV: "${APP_ENV:-lab}"
      APP_VERSION: "${APP_VERSION:?Version required}"
    user: "10001:10001"
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    tmpfs:
      - /tmp:rw,nosuid,nodev,size=16m
    ports:
      - "127.0.0.1:18080:8080"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 8
      start_period: 5s
    restart: "no"
```

This Compose file has no `build:` section; the image is built first and then referenced. This separates **artifact selection** from **runtime configuration**. Binding to loopback limits external exposure; if host port `18080` is occupied by another service, switch to a **verified** free port rather than stopping someone else's service.

### 8.3. Create a Secret-Free `lab.env`

```dotenv
IMAGE_REF=release-preflight-lab:local
APP_VERSION=lab-v1
APP_ENV=lab
```

`lab.env` is solely for Compose interpolation and **contains no tokens/passwords**. In real projects, place non-sensitive variables in versioned release configs and deliver runtime secrets via a secret manager or Compose secrets.

### 8.4. Inspect the Model Before Creating Containers

```bash
# Run only on an authorized lab Docker Engine/VM.
docker context show
docker compose --env-file lab.env -p release-preflight-lab config --quiet
docker compose --env-file lab.env -p release-preflight-lab config --images
docker compose --env-file lab.env -p release-preflight-lab config --hash

# Check the exact image reference and key fields;
# never post full config to public channels if it contains sensitive data.
docker compose --env-file lab.env -p release-preflight-lab config
```

Expected: valid model, image `release-preflight-lab:local`, `APP_ENV` `lab`, `APP_VERSION` `lab-v1`, host port `127.0.0.1:18080`, user `10001:10001`, `read_only` enabled, and healthcheck configured.

**Note:** `config --quiet` does not contact any registry and does not verify that the image exists in the local daemon. It **does not guarantee** port 18080 is free, the image will start, or app health will pass.

### 8.5. Build the Local Image and Record Its Image ID

Inside the dedicated lab directory only:

```bash
docker build --progress=plain -t release-preflight-lab:local .

# An image ID computed by Docker Engine for the image configuration.
docker image inspect release-preflight-lab:local \
  --format 'ID={{.Id}} OS={{.Os}} ARCH={{.Architecture}}'
docker image inspect release-preflight-lab:local \
  --format 'ENV={{json .Config.Env}} USER={{.Config.User}}'
```

Expect a `sha256:...` image ID; verify from config that the Dockerfile set the non-root `USER` and right `CMD`. Never post `image inspect` output containing real env secrets from production projects.

**This is not yet a release:** the local image has no registry manifest digest, signatures/provenance, or official release test evidence. The goal is understanding image IDs and configs before moving to a registry-pinned workflow.

### 8.6. Create the Lab Container After Preflight PASS

Once you have confirmed the Docker context is a lab environment, port 18080 is unused, and the image belongs to this lab:

```bash
docker compose --env-file lab.env -p release-preflight-lab \
  up -d --no-build --pull never --wait --wait-timeout 60

docker compose --env-file lab.env -p release-preflight-lab ps
CID="$(docker compose --env-file lab.env -p release-preflight-lab ps -q api)"
docker inspect --format 'container_image_id={{.Image}}' "$CID"
docker inspect --format '{{json .Mounts}}' "$CID"

# Bypass system proxy when querying loopback in a lab VM.
curl --noproxy '*' --fail --silent http://127.0.0.1:18080/health
curl --noproxy '*' --fail --silent http://127.0.0.1:18080/version
```

Expected: `/health` returns `ok`, `/version` returns `lab-v1`, and `docker inspect` shows the container image ID matching the locally built image. If your host lacks `curl`, use another HTTP client; **never install curl into the image** just to probe from the host.

**Skip this step if the port conflicts or the project name is owned by someone else.** `--wait` waits for container health/running, not business API correctness. On timeout, inspect `docker compose ... ps` and `logs` instead of blindly increasing production resources.

### 8.7. Change One Config Value Without Changing the Image

Edit **only** one line in `lab.env`:

```dotenv
APP_VERSION=lab-v2
```

Keep `IMAGE_REF=release-preflight-lab:local` and `APP_ENV=lab`. Then run:

```bash
docker compose --env-file lab.env -p release-preflight-lab config --quiet
docker compose --env-file lab.env -p release-preflight-lab config --hash
docker image inspect release-preflight-lab:local --format '{{.Id}}'

# Lab only; Compose compares config and recreates if needed.
docker compose --env-file lab.env -p release-preflight-lab \
  up -d --no-build --pull never --wait --wait-timeout 60

CID="$(docker compose --env-file lab.env -p release-preflight-lab ps -q api)"
docker inspect --format 'container_image_id={{.Image}}' "$CID"
curl --noproxy '*' --fail --silent http://127.0.0.1:18080/version
```

Expected: `/version` returns `lab-v2`, the service configuration hash changes, yet the **image ID stays identical**. Compose recreated the container because the environment changed, even though Docker built no new image.

**Lesson:** A "deployment version" can change because of config rather than code/image. Release records must capture **both the artifact digest and configuration revision**; comparing image hashes alone misses configuration-driven incidents.

### 8.8. Scoped Lab Cleanup

```bash
docker compose --env-file lab.env -p release-preflight-lab down

# Remove only the lab image, after confirming no other container uses it.
docker image rm release-preflight-lab:local
```

Never run `docker system prune`, `docker volume prune`, `docker compose down -v`, or bulk removal commands. After cleanup, the host lab source directory remains so learners can inspect or diff files.

## 9. Real Release Preflight: Separating "Reading Evidence" from "Deploying"

In staging/production, **trusted inputs must come from the CI release record**, not from an operator typing a tag manually:

```text
Release ID:       REL-2026-XXX             (example ID)
Source commit:    <FULL_COMMIT_SHA>
Image repo:       registry.example.invalid/team/api
Image digest:     sha256:<APPROVED_DIGEST>
Digest kind:      OCI index / platform manifest
Platforms:        linux/amd64, linux/arm64
Test evidence:    <CI_JOB_OR_ATTESTATION_ID>
Signature/policy: <VERIFIED_SIGNER_AND_RESULT>
SBOM/scan:        <REPORT_REF_AND_POLICY_RESULT>
Config revision:  <GIT_COMMIT_OF_DEPLOYMENT_CONFIG>
Compose inputs:   <FILES + PROFILES + ENV_SOURCE + PROJECT>
Data plan:        <MIGRATION_AND_RESTORE_PLAN>
Rollback:         <PREVIOUS_DIGEST_AND_CONFIG>
Approval:         <CHANGE_TICKET + OWNERS>
```

Values inside `<...>` are **form placeholders**, not real image IDs. Store only identifiers and secret-store links; **never record tokens, passwords, or private keys in a release record**.

### 9.1. Using the Expected Digest as Source of Truth

A deployer must know **what was approved** before querying the registry; if you take the registry's current output as your expected digest, a tampered tag could "verify" against its own altered state.

```mermaid
flowchart LR
    E["Expected digest from trusted CI release"] --> CMP{"Compare to actual digest<br/>of image ref in registry"}
    R["Registry manifest of tag/ref"] --> CMP
    CMP -->|"Match"| PROV["Verify provenance, signer,<br/>platform, scan"]
    CMP -->|"Mismatch"| STOP["NO-GO: keep existing release"]
    PROV -->|"PASS"| CONF["Resolve/diff Compose config"]
    PROV -->|"FAIL"| STOP
    CONF -->|"PASS"| ALLOW["Eligible for rollout approval"]
    CONF -->|"FAIL"| STOP
```

If you release images directly as `repository@sha256:<DIGEST>` from the start, you do not rely on mutable tags to select the runtime artifact. You must still verify that the digest is **signed, approved, and served by the registry for the desired platforms**.

### 9.2. Bash Preflight Skeleton: Digest Format and Registry Check

This is a **logic template**, not a pipeline with complete signing/policy enforcement:

```bash
#!/usr/bin/env bash
set -euo pipefail

: "${APPROVED_REPO:?Missing approved repository}"
: "${APPROVED_DIGEST:?Missing digest from release record}"

# Enforce sha256: + 64 lowercase hex characters.
if [[ ! "$APPROVED_DIGEST" =~ ^sha256:[0-9a-f]{64}$ ]]; then
  echo "NO-GO: invalid digest format" >&2
  exit 1
fi

APP_IMAGE_REF="${APPROVED_REPO}@${APPROVED_DIGEST}"
export APP_IMAGE_REF

echo "Checking pinned registry artifact (no secrets printed)..."
docker buildx imagetools inspect "$APP_IMAGE_REF" >/dev/null

# Note: next steps must check signature/provenance/platform/scans
# through organizational policy gates, not implemented in this skeleton.
echo "Registry manifest exists; security/config gates are still required."
```

This snippet **fails fast if the ref is missing/malformed or the registry cannot serve the digest**, but `imagetools inspect` **does not verify signatures**. Without security gates, **never deploy to production based solely on this script**.

### 9.3. Validating the Compose Model with Exact Deploy Inputs

```bash
# Example; files must exist in the real deployment repository.
# IMAGE_REF must be bound to APP_IMAGE_REF from the release record.
IMAGE_REF="$APP_IMAGE_REF"
export IMAGE_REF

docker compose \
  -f compose.yaml -f compose.prod.yaml \
  --env-file ./config/release.env \
  -p payments-prod config --quiet

docker compose \
  -f compose.yaml -f compose.prod.yaml \
  --env-file ./config/release.env \
  -p payments-prod config --images

docker compose \
  -f compose.yaml -f compose.prod.yaml \
  --env-file ./config/release.env \
  -p payments-prod config --hash
```

In real deployments, verify **which services** use `IMAGE_REF` and which services still have other image tags. If `compose.prod.yaml` has an `image` override, the final value may not be `APP_IMAGE_REF`. **Never run only `config -q` and assume images are pinned**; you must inspect the `--images` output and check policy for auxiliary images.

### 9.4. Steps That Must Never Be Executed "Silently" During Preflight

- Never pull, tag, or push images on your own when the user only requested a non-mutating check.
- Never update production `.env` or secrets files just to "make `config -q` pass."
- Never delete or recreate containers, volumes, or networks when the model has not been approved.
- Never fall back to the `:latest` tag when a digest is missing.
- Never enable `--privileged`, host networking, or Docker socket mounts to test an image.
- Never turn an untrusted CI workspace into the sole source of release manifests and signing credentials.

## 10. Observing Changes Before Deployment: Plans, Diffs, and the TOCTOU Trap

### 10.1. Dry Run Helps Observe Changes, Not Prove Full Safety

Compose v2 versions that support the global `--dry-run` option can simulate certain operations, for example:

```text
# For reference only when the Docker Compose CLI in use supports it.
docker compose --dry-run -p payments-prod up -d
```

Depending on the version, dry-run may show planned pulls, network/volume creation, service recreates, and so on, yet it **does not guarantee checking all side effects, access permissions, migrations, or health**. In particular, never treat a dry-run on a laptop or context A as a valid plan for server or context B.

**A plan is not an atomic transactional snapshot.** Between the time you check the digest and the time you deploy, another operator might edit Compose inputs, rotate secrets, move tags, bind the host port, or alter the Docker daemon/network. Reduce this risk by pinning digests, freezing the config revision, recording approval, locking concurrency/maintenance windows, and re-verifying right before any write step.

### 10.2. Classifying Diffs by Risk Level

| Change | Common Risk | Required Approval / Check |
| --- | --- | --- |
| Only image digest changed | Runtime dependencies/API changed | Tests, scans, platform, startup, rollback image |
| `APP_ENV` or DB endpoint changed | Sending traffic/data to another environment | DB owner, access scope, synthetic/prod safety |
| Volume source/destination changed | App reads different data, obscures files, loses state | Volume owner, backup/restore, migration |
| Host port/interface changed | Exposing to the Internet or port collision | Ingress/firewall/TLS/security review |
| `user` or capabilities changed | Permission denied or reduced isolation | Runtime/file permissions, least privilege |
| Healthcheck timeout changed | False unhealthy or delayed failure detection | Startup baseline, retries, readiness |
| Memory/CPU limits changed | OOM, insufficient scheduler capacity | Sizing, load tests, error budgets |
| `depends_on`/network changed | Startup race, lost connectivity | DNS, dependency readiness, network policy |
| Restart/stop grace changed | Task killed before flushing data | Graceful shutdown, draining, messaging |
| Schema-breaking database migration | Code rollback becomes incompatible | Expand/contract, backups, migration rehearsal |

### 10.3. CI/CD Should Not Auto-Approve Every Diff

A configuration can be **syntactically valid yet dangerous for business operations**: Docker Compose does not know that the "payments-api" service must not use a staging database, or that a named volume holds irreplaceable data. Use a policy engine, allowlists, and/or owner approval for sensitive changes.

## 11. Release Plan: Low-Risk Order of Operations

For single-host Compose, a typical plan is:

1. **Freeze release inputs:** commit/source, image digest, config files, env sources, and rollback record.
2. **Read-only preflight:** context, registry manifest/platform, signatures/attestations, scans, `config -q`/images/hash, diff, and data plan.
3. **GO/NO-GO approval:** application owner, SRE/security, and DBA when migrations are involved.
4. **Verify backup/restore:** especially for persistent volumes and migrations.
5. **Prepare the runtime environment:** capacity, Docker Engine version, networks, volumes, secrets, and pull permissions. Only mutate if authorized.
6. **Controlled deployment:** choose canary/blue-green if needed to avoid replacing the entire fleet; single-host Compose does not have a built-in rolling strategy like an orchestrator.
7. **Post-deployment verification:** image ID, health, startup logs, API smoke tests, latency/error rates, and data state.
8. **Commit release record:** actual artifact/config, timestamp and outcomes, approver, and rollback plan.

### 11.1. Single-Host Compose Is Not a Full Rolling-Deployment System

`docker compose up -d` creates/recreates containers when config or image changes and can disrupt the service being replaced. `--wait` helps wait for running/healthy state, but does not automatically create canary traffic splitting or blue-green routing. If zero or near-zero downtime is required, design reverse-proxy/canary slots, graceful stop, health/readiness gates, and compatible data—or use an appropriate orchestrator.

Example **solely illustrating execution syntax after approval**:

```text
docker compose -f compose.yaml -f compose.prod.yaml \
  --env-file ./config/release.env -p payments-prod \
  up -d --no-build --pull always --wait --wait-timeout 120
```

With digest-pinned image references, `--pull always` can help verify registry/pull availability at deploy time; **it does not replace signature verification**. `--no-build` prevents silently creating a local artifact that differs from the approved digest.

**Never copy-paste the production command above into a terminal just to test:** it can recreate containers. This step is only valid after gates PASS and change authorization is granted.

### 11.2. Keep Config and Deployment Together as One Release Unit

If image digest A is approved with `DB_SCHEMA_VERSION=5` but an operator accidentally deploys A with `DB_SCHEMA_VERSION=4`, image integrity still PASSES while the application may fail. It is better to store a release manifest or commit **containing the digest + non-secret config revision + references to secret versions**, and use that exact manifest to deploy and roll back.

**Never store raw secrets in a Git manifest.** Record the **secret name/version reference** and manage actual values via a secret manager; verify secret mount scope without dumping values.

## 12. Post-Rollout Verification: Is the Container Actually Running the Approved Image?

### 12.1. Compare Image ID / Container ID at the Right Layer

```bash
# Run read-only after an approved rollout.
docker compose -p PROJECT ps -a
CID="$(docker compose -p PROJECT ps -q SERVICE)"
docker inspect --format \
  'id={{.Id}} image_id={{.Image}} state={{.State.Status}}' \
  "$CID"

# Use the digest-pinned image ref (or exact release local tag).
docker image inspect "$APP_IMAGE_REF" --format '{{.Id}}'
docker image inspect "$APP_IMAGE_REF" --format '{{json .RepoDigests}}'
```

Comparing `container .Image` against `docker image inspect .Id` **on the same daemon/platform** confirms the container was created from the pulled image ID. Then trace the mapping between image ID ↔ manifest digest from registry sources and pull-time evidence. **Never compare an image ID directly to an index digest as if the two strings must be equal.**

### 12.2. Checking What Image ID Does Not Reflect

- Runtime config: `docker inspect .Config.Env` may contain secrets, so query only non-sensitive keys/values or compare redacted data.
- Mounts and volumes: `docker inspect .Mounts`, volume labels/owner, file permissions; never read user data unnecessarily.
- Network/port: service DNS, published host interface, firewall, and TLS endpoints.
- Health/readiness: `docker compose ps`, health details, app-level readiness, dependency state.
- Resources: container memory/CPU/PID limits and host capacity.
- Release marker: app version endpoint and release ID; helpful for observation, yet **does not replace digests/attestations**.

### 12.3. Technical Success Does Not Automatically Mean User Success

`docker compose up --wait` returning 0 proves only that Compose's running/healthy conditions were checked. An application can return HTTP 200 at `/health` while writing to the wrong DB, causing authorization errors, or increasing latency. Establish an **observability window** with thresholds for errors, latency, throughput, queue backlog, and critical business flows; if thresholds are exceeded, halt rollout or roll back per the runbook.

## 13. Rollback: Restoring Both Artifact and Configuration

An effective rollback must return to **a known-working pair**:

```text
Before release:
  image_digest = sha256:<D_OLD>
  config_revision = C_OLD
  database_schema = S_OLD

After release:
  image_digest = sha256:<D_NEW>
  config_revision = C_NEW
  database_schema = S_NEW
```

If S_NEW is not backward-compatible with code at D_OLD, rolling back the Docker image will **not restore operation**. Migrations require an **expand/contract** strategy, compatible deployments, backups, and a tested restore runbook.

### 13.1. Controlled Rollback Procedure

1. Identify the failure and impact; pause dependent changes and preserve logs/evidence.
2. Verify `D_OLD` is still retrievable from the registry (pin by digest; never assume an old tag didn't move).
3. Restore **C_OLD** from the approved release manifest/commit, including matching mounts/ports/resources/secret references.
4. Assess schema/data `S_NEW`: is running D_OLD permitted? Is a restore or schema repair needed?
5. Execute the rollback via Compose/Swarm mechanics after approval.
6. Verify container image ID, app health, data integrity, and error budget post-rollback.
7. Log the audit/incident record and block the pipeline from continuously re-rolling out the broken version.

### 13.2. Compose Rollback Has No Universal Undo Button

In Compose, rollback usually means **re-applying the previous digest-pinned release files/configs**, not running a universal `docker compose rollback` command. The old Docker image may have been pruned locally while still present in the registry; if the registry is unreachable, your rollback plan must account for caching/pulling and retention beforehand.

**Never run `docker compose down -v` for a "clean rollback":** `-v` can delete managed named/anonymous volumes and destroy data. Never delete networks or volumes to fix an image digest mismatch.

### 13.3. In Docker Swarm

Swarm services have `UpdateConfig` and support `docker service rollback SERVICE`, as well as `--update-failure-action rollback` for certain task update failure scenarios. However, that rollback **reverts to the service specification**, not automatically reversing database schemas or restoring volume data. Inspect `docker service inspect`, `docker service ps`, and service health before and after.

```text
# Read-only.
docker service inspect --pretty SERVICE
docker service ps --no-trunc SERVICE

# THIS IS A WRITE OPERATION, only after approval.
docker service rollback SERVICE
```

Swarm also supports pinning image digests when resolving service images per registry/manager permissions; nevertheless, you must **verify the approved target digest** and ensure workers can pull the image for their platforms.

## 14. Pre-Release Diagnostic Table

| Symptom | Hypothesis to Check | Evidence and Action |
| --- | --- | --- |
| `config -q` PASSES but deployment runs an unexpected image | Image reference interpolated/overridden by another file | `docker compose config --images`, compare against approved digest |
| Same tag, digest just changed | Tag republished or registry policy allows overwrites | `imagetools inspect`, release record, tag immutability; NO-GO on mismatch |
| Local image ID differs from registry hash | Comparing **config digest** against **manifest/index digest** | Map image ID ↔ manifest/platform; never compare two different hash types directly |
| CI amd64 test PASSES but arm64 pull/start fails | Missing platform manifest or incompatible binary | Registry manifest list, target node arch, per-platform tests |
| `imagetools inspect` succeeds but signature verify fails | Registry has artifact, but identity/signature policy fails | Halt release, investigate provenance/signer; never bypass the gate |
| `RepoDigests` empty on local image | Image only built/tagged locally, not pulled/pushed | Check build/export path; do not assume tampering |
| Compose image pinned right, app uses staging DB | Wrong env interpolation/override, unsafe fallback env | Resolved config, endpoint allowlist, `:?` guard |
| Runtime fails despite valid YAML | Missing secrets, permissions, health/entrypoint, or mount path | Inspect service config, secret references, logs, and permissions |
| New image has right files, container sees old files | Bind/named volume obscuring image filesystem | Inspect mounts, owner/source/target; never delete volume to test |
| Unexpected public port after change | `ports` omitted bind interface or another override applied | Resolved ports, listener/firewall/TLS review |
| Health PASSES yet customers still fail | Shallow healthcheck, DB/traffic/query failures | Business smoke tests, error rate, latency, dashboards |
| Container runs old image ID | Image/tag may be new, container not recreated | Compare `docker inspect .Image` to expected image ID |
| `docker compose up --wait` times out | App startup/healthcheck/resources/network | Service logs, health inspect, config diff; do not spam force-recreate |
| Rollback to old image still fails | Incompatible data migration or old config not restored | Schema plan, config revision, restore test |
| Registry returns digest, target node cannot pull | Registry auth/TLS/network or platform mismatch | Node/Engine network, least-privilege credentials, manifest platform |
| `config --hash` unchanged yet behavior differs | Data/secrets/external endpoints changed outside Compose | Check external dependencies/versions/secret rotation |
| `--lock-image-digests` generates unexpected override | Registry tag moved or resolved in different environment | Compare expected digest, review override file, do not auto-apply |

### 14.1. Distinguishing Three Cases Behind "Wrong Version Running"

**Case A — Wrong tag:** CI released `api:2.7`, yet the server resolved the tag to a different digest. Recreating containers from that tag just deploys an unapproved artifact faster. Fix: compare against the trusted release digest, stop, and restore the exact ref.

**Case B — Wrong config:** The image has the exact digest, yet a different `--env-file` flipped `DATABASE_URL` or a feature flag. Rebuilding the image or pruning cache fixes nothing. Fix: inspect the merged/interpolated model and re-validate configuration.

**Case C — Runtime not updated:** Registry and config are right, yet the container still runs an image ID from the previous release. Fix: perform an approved rollout/reconcile on that service, then verify convergence and readiness. **Never call this a "corrupted image cache" without evidence.**

## 15. Simulated Scenario: New Release Changes Both Image and DB Config

Suppose a payment system is running:

| Component | Release R1 (Running) | Release R2 (Proposed) |
| --- | --- | --- |
| Image | `payments-api@sha256:<D1>` | `payments-api@sha256:<D2>` |
| Source | Commit `A1` | Commit `B2` |
| Image platforms | `linux/amd64`, `linux/arm64` | CI tested only `linux/amd64` |
| Database URL | `db-primary.internal:5432` | `db-staging.internal:5432` |
| Named volume | `payments_attachments` | `payments_attachments-v2` |
| Host port | `127.0.0.1:18080` | `0.0.0.0:18080` |
| Memory limit | 1 GiB | 256 MiB |
| Migration | Schema version 5 | Add column, drop legacy column |
| Rollback | D1/C1/S5 | D1 cannot read new schema |

**Problem:** R2's Docker Compose config may be completely valid syntactically, and D2 may exist with a full SHA-256. Yet this **is not a release permitted to proceed**.

### 15.1. Items That Must Be Flagged NO-GO

1. **Missing multi-platform tests:** arm64 target is unverified under release policy.
2. **Unintended DB endpoint change:** risks sending production traffic to staging or leaking data.
3. **Volume name changed:** the service could see an empty dataset or write to the wrong storage location.
4. **Expanded port exposure:** changing loopback to all interfaces widens the attack surface.
5. **Reduced memory without sizing tests:** risks OOM/crash loops.
6. **Rollback-breaking migration:** D1/C1 may be incompatible with the new schema with no tested recovery path.

**Simulation verdict:** Set R2 to **NO-GO** until arm64 is tested or target node restriction is approved, DB/port/volume diffs are fixed, memory is measured, and a compatible migration/rollback plan exists. Passing `imagetools inspect D2` eliminates none of the six configuration risks above.

### 15.2. Conditions That Could Turn the Release to GO

- D2's origin, signatures/attestations, and test matrix match target architectures.
- The diff contains only changes covered by an owner-approved change ticket.
- The DB URL is allowlisted for the right environment; secrets are scoped and versioned.
- The existing named volume is retained; if storage truly migrates, copy/migration/restore has been tested.
- The memory limit passes load/smoke tests with OOM monitoring active.
- The schema migration follows an expand/contract strategy; image/config rollback still works, or a restore plan is tested.
- Previous digest D1 remains retrievable, with release manifests and backup evidence ready.

## 16. CI/CD Gates: Automate What Is Checkable, Never Guess Business Logic

### 16.1. Separate Responsibilities Across Multiple Steps

```mermaid
flowchart TD
    INPUT["Signed CI release metadata<br/>repo + approved digest + commit"] --> REGISTRY["Registry manifest / platform"]
    REGISTRY --> SIG["Signer/provenance/SBOM<br/>policy gate"]
    SIG --> COMPOSE["Render Compose with exact<br/>files, env sources and project"]
    COMPOSE --> POLICY["Validate image refs, ports,<br/>mounts, secrets, resources"]
    POLICY --> DATA["Migration, backup, restore<br/>manual owner approval if needed"]
    DATA --> GONOGO{"GO / NO-GO"}
    GONOGO -->|"NO-GO"| STOP["Do not push, recreate or deploy"]
    GONOGO -->|"GO"| RELEASE["Controlled rollout by digest"]
    RELEASE --> CHECK["Container ID, health,<br/>app smoke, SLO and data"]
    CHECK --> AUDIT["Record actual artifact + config"]
```

Every gate must **return a non-zero exit code on FAIL**. A step labeled "verify digest" that only runs `docker compose config -q` **does not verify digests**; a step labeled "verify image signature" that only runs `imagetools inspect` **does not verify signatures**.

### 16.2. Minimum Automatable Checklist

| Automated Check | Required PASS Outcome |
| --- | --- |
| Required release vars | Approved digest, repo, source SHA, and config revision non-empty |
| Digest format | `sha256:` + 64 hex chars and repo in allowlist |
| Registry access | Resolves the exact approved digest |
| Target platforms | Manifests present for deployment platforms |
| Artifact identity | Signature/provenance identity matches policy and binds to digest |
| Release tests | Test reports/binary identity tied to same digest/platform |
| Security scan | SBOM/scan findings meet published policy |
| Compose syntax | `config --quiet` PASSES with exact `-f`, `--env-file`, project |
| Compose images | All service images pinned by digest or covered by approved exception |
| Sensitive configuration | No `privileged`, no host socket/sensitive binds outside allowlist |
| Ports & mounts | No changes outside approved diff and no impact on production data |
| Health/resources | Readiness/health present; limits match contract |
| Data compatibility | Migration/backup/restore approval if schema changes |
| Rollback | Previous digest + config + storage plan recoverable |

### 16.3. Release Pipeline Pseudocode

```text
release = load_trusted_release_record()
assert release.digest_is_approved
assert release.source_revision_is_approved

manifest = registry.fetch_by_digest(release.repo, release.digest)
assert manifest.digest == release.digest
assert all_target_platforms_are_available(manifest, release.nodes)

assert verify_signature_and_builder_identity(release.digest, trusted_policy)
assert verify_tests_scan_provenance_for_same_digest(release)

model = compose.render_with_exact_inputs(release.compose_files,
                                         release.env_sources,
                                         release.project)
assert model.is_valid
assert model.images_match_approved_digests
assert policy.check_ports_mounts_secrets_resources(model)
assert approved_diff_matches_expected_changes(model)
assert data_compatibility_and_restore_plan_is_approved

if not all_gates_pass:
    stop_without_creating_new_containers()
else:
    request_approval_and_execute_controlled_rollout()
    verify_actual_images_configuration_and_application_health()
    record_audit_or_trigger_approved_rollback()
```

This is **design pseudocode**, not an executable script; functions like `registry.fetch_by_digest` and `verify_signature_and_builder_identity` must be implemented using your organization's real tooling. Never pretend signature/scan checks ran if only Docker Compose CLI is available.

### 16.4. When Is Human Approval Required?

A policy engine can automatically flag an unapproved image digest or a port open on `0.0.0.0`, yet it usually **cannot verify** whether dropping a database column is safe for business logic. Changes to data, secrets, or public network exposure require explicit owners. When granting exceptions, record who approved, expiration, and monitoring/rollback conditions.

## 17. Security in Preflight and Privilege Boundaries

### 17.1. Untrusted Inputs

- Image tags or `.env` files produced by an untrusted job or PR.
- Dockerfile build scripts that could use credentials inside `RUN` to exfiltrate data.
- Registry caches populated by unapproved CI branches.
- Compose configs allowing mounts of `/var/run/docker.sock`, host root, `--privileged`, or host namespaces.
- Attestations signed by an identity outside policy.
- Old override files reused across different environments.

Never let **the same job** both evaluate an untrusted release PR and hold permissions to push to the registry, deploy to production, or read production secrets. Separate **test/build**, **verify/approve**, and **deploy** into distinct trust boundaries.

### 17.2. Checking Digests Does Not Replace Checking Execution Privileges

An image signed by a legitimate team can still request excessive privileges, harbor vulnerabilities, or send data to the wrong endpoint if misconfigured. Security review must cover both the image artifact and deployment model:

| Layer | Controls |
| --- | --- |
| Artifact | Digest, signatures, source provenance, SBOM/scans |
| Docker runtime | Non-root, `cap_drop`, `read_only`, seccomp/LSM, no privileged |
| Secrets | Secret manager/Compose secrets, service-scoped, rotated, never logged |
| Network | Minimize published ports, TLS, service network isolation |
| Storage | Named volume/bind owner, backups, encryption, permissions |
| Supply chain | Trusted CI, pinned dependencies, no untrusted cache writers |
| Rollout | Approval, rate limiting/canary, monitoring, and rollback evidence |

### 17.3. Avoid Leaking Data During the Check Step Itself

`docker compose config` or `docker inspect` can print env vars, internal hostnames, credential-bearing URLs, or misplaced secrets in env. Never push full config/inspect output to public logs. **Compare sensitive values through secret names/versions and policy outcomes**, not plaintext values.

In Bash scripts, avoid `set -x` while handling credentials, never embed tokens in command-line URLs, and never print `docker login` credentials. Restrict access to audit artifacts and enforce formal retention.

## 18. GO/NO-GO Checklist Before Creating a New Container/Release

| Check Item | When Is It PASS? |
| --- | --- |
| Docker context/daemon | Exact target approved by owner |
| Project/service | Exact Compose project/profile and services being updated |
| Source revision | Full commit SHA matches release record |
| Digest from CI | Exact approved repository and `sha256` |
| Registry/manifest | Digest exists; not replaced by latest tag |
| Platform | Image matches fleet and has corresponding tests |
| Signatures/provenance | Matches trusted signer/builder/source and policy |
| Security/SBOM | Scan gate meets threshold; exceptions approved |
| Compose config | `config -q` PASSES with exact `-f/--env-file` |
| Image references | `config --images` shows exact digest, no out-of-policy tags |
| Expected diff | No port/volume/env/resource changes outside ticket |
| Runtime privileges | No unapproved privileged/host socket/extra caps |
| Network & TLS | Ingress/firewall/DNS ready and environment-appropriate |
| Secrets | Valid secret references and least privilege, no plaintext leaks |
| Volumes | Clear owner/source/driver/backups/restore plan |
| Health/readiness | Healthchecks, smoke tests, and monitoring thresholds defined |
| Capacity | Host/cluster has enough memory/CPU/disk and ports; registry pull available |
| Database migration | Rehearsed with backward-compatibility/restore plan |
| Rollback artifact | Previous image digest still retrievable |
| Rollback config | Previous config revision and secret refs still valid |
| Change approval | GO/NO-GO has accountable owner and maintenance window |
| Post-rollout verify | Plan to check container image ID, health, SLO, and data |
| Audit | Release ID, digest, config revision, approver, and outcomes logged |

**When a mandatory check lacks evidence, record FAIL/UNKNOWN and stop.** Never promote UNKNOWN to PASS by guessing or saying "last deploy worked so it's probably fine."

## 19. Practice Exercises and Self-Assessment Questions

### 19.1. Practice Exercises

1. **Read-only:** run `docker context show` and identify the target daemon; explain why a laptop context differing from a CI release context can yield false conclusions.
2. Compare `repo/app:2.7.0`, `repo/app@sha256:<INDEX>`, `repo/app@sha256:<PLATFORM_MANIFEST>`, and local `sha256:<IMAGE_CONFIG>`; identify what each hash represents.
3. Run `docker buildx imagetools inspect` on **an authorized readable image in a registry** and record its platforms; use only real registry-returned digests without inventing hashes.
4. On paper, write a CI rule enforcing a 64-hex `sha256:` digest plus repository allowlist matched against a trusted release record.
5. Analyze why a valid digest alone does not prove an artifact was built by valid CI; add a signature/provenance identity policy.
6. Create the Dockerfile, `app.py`, `compose.yaml`, and `lab.env` from Section 8 in a dedicated lab directory.
7. Run `docker compose --env-file lab.env -p release-preflight-lab config -q`, `--images`, and `--hash`. State what each flag **does not check**.
8. Build `release-preflight-lab:local`; use `docker image inspect` to inspect the image ID, OS/arch, and non-root user.
9. On a lab VM only, run `docker compose up -d --no-build --pull never --wait`, call `/health` and `/version`, and match container `.Image` against the local image ID.
10. Change `APP_VERSION` from `lab-v1` to `lab-v2`, compare `config --hash` before/after, and explain why the new container can still share the **same image ID**.
11. Analyze two Compose files with different `image` fields due to `-f` overrides; show how to verify the final image with `config --images`.
12. Review a `ports: ["8080:8080"]` config and propose restricting it to loopback when used only for reverse proxy/local testing.
13. Given a named volume `db-data` about to be renamed, describe how to detect data-obscuring/missing-data risks before recreating.
14. Classify Release R2 in Section 15's table as GO or NO-GO and write the justification per check.
15. Design an **expand/contract** migration allowing D_OLD to keep running during the schema change; explain when rollback becomes impossible.
16. Diagram a pipeline: build/test → push digest → signature/provenance/scan → Compose model validation → approval → deploy → runtime verification.
17. Distinguish `docker service rollback` in Swarm from reapplying an old digest-pinned Compose config; explain their limitations with database data.
18. Draft a release record template covering old/new digests, old/new config revisions, platforms, CI test reports, and restore plans **without storing secrets**.

### 19.2. Conceptual Questions

1. Why are tags like `latest` or `2.7.0` not immutable identifiers?
2. How do registry manifest digest, index digest, and image ID differ?
3. When pinning an index digest, why can two nodes amd64/arm64 have different image IDs?
4. Why might directly comparing `docker image inspect .Id` with a registry digest report "different" even for the right image?
5. Can a digest prove publisher identity or absence of CVEs?
6. Which two distinct layers do `docker buildx imagetools inspect` and `docker compose config -q` check?
7. Why does `--resolve-image-digests` not replace release approval?
8. What is `--lock-image-digests` used for, and why must the override file be reviewed?
9. Why can two environments sharing `compose.yaml` with different `--env-file` inputs yield different runtime configs?
10. Do `services.api.env_file` and top-level CLI `--env-file` serve the same role?
11. What can appear in `docker compose config` output that prohibits logging it publicly in full?
12. Why is `config --hash` neither a security signature nor an indicator of DB state?
13. Why does passing `docker compose up --wait` still require smoke tests?
14. What happens when mounting a volume over a path that already has files in the image?
15. When is changing `127.0.0.1:18080` to `18080` a security change?
16. Why can a release that only changes an env version cause Compose to recreate a container without changing the image ID?
17. How do you verify a running container uses the exact approved image artifact?
18. Should a release with the right image digest but wrong DB endpoint be marked GO?
19. Why does rolling back an image not undo data migrations?
20. How do single-host Compose and Swarm differ in update/rollback mechanisms?
21. Why keep the previous digest, previous config, and backup plan together in the release record?
22. If dry-run shows zero errors, can you skip approval and post-deploy monitoring?

## 20. Summary and References

### 20.1. Mental Model Before Every New Version

```text
EXPECTED = trusted release record:
  repo + digest + platform + source + signature + tests
  config revision + env source + secrets references
  data migration plan + rollback/backup

OBSERVED = registry manifest + resolved Compose model
  + target Docker Engine/cluster + currently running state

CHECK:
  EXPECTED artifact == OBSERVED artifact (matching digest type/platform)
  EXPECTED config changes == APPROVED config diff
  security/test/data/rollback gates == PASS

ONLY THEN:
  controlled rollout
  verify actual container image ID + health + app SLO
  record or roll back under approved procedure
```

**Conclusion:** To release a new Docker version under control, **pin the exact image by digest, verify its origin and platforms, render the exact configuration to be applied, evaluate data/permission/network diffs, prepare rollback, and only then permit recreation**. Digests make the artifact immutable; configuration governs **where it runs, under which permissions, and against which data**. Only when both are verified do you have a trustworthy foundation for a new release.

### 20.2. Official Docker Documentation

- [Docker Docs — Docker image pull](https://docs.docker.com/reference/cli/docker/image/pull/): tags, pulling by digest, and pinning immutable references.
- [Docker CLI — docker buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/): image manifest/index digests, platforms, `--raw`, and attestations.
- [Docker CLI — docker image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/): image ID, configuration, OS/architecture, and RepoDigests.
- [Docker CLI — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): container image ID, ports, mounts, and runtime state.
- [Docker CLI — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/): canonical model, `--quiet`, `--images`, `--hash`, `--resolve-image-digests`, and `--lock-image-digests`.
- [Docker Docs — Compose interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/): merging and interpolating variables from shell/`.env`/`--env-file`.
- [Docker Docs — Compose environment precedence](https://docs.docker.com/compose/how-tos/environment-variables/envvars-precedence/): precedence of runtime env vars.
- [Docker Docs — Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/): runtime/build secrets and sensitive data management.
- [Docker Docs — Compose startup order](https://docs.docker.com/compose/how-tos/startup-order/): `depends_on` and healthcheck semantics.
- [Docker CLI — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/): `--no-build`, `--pull`, `--wait`, `--wait-timeout`, and recreation.
- [Docker CLI — docker compose dry-run](https://docs.docker.com/reference/cli/docker/compose/dry-run/): simulating operations to review plans.
- [Docker CLI — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/): container/network/volume scope when tearing down a project.
- [Docker Docs — Provenance attestations](https://docs.docker.com/build/metadata/attestations/slsa-provenance/): build origin, source, builder, and image metadata.
- [Docker Docs — SBOM attestations](https://docs.docker.com/build/metadata/attestations/sbom/): software/components inside an image and generating SBOMs.
- [Docker Docs — Image digests and multi-platform](https://docs.docker.com/build/building/multi-platform/): differences between manifest indexes and platform-specific images.
- [Docker Docs — Storage volumes](https://docs.docker.com/engine/storage/volumes/): volume persistence and obscuring image data on mount.
- [Docker Docs — Deploy services to a swarm](https://docs.docker.com/engine/swarm/services/): Swarm service specs, rolling updates, and rollbacks.
- [Docker CLI — docker service update](https://docs.docker.com/reference/cli/docker/service/update/): `--image`, update/failure/rollback policies.
- [Docker Docs — Content trust and signatures](https://docs.docker.com/engine/security/trust/): Docker content trust history and publisher verification concepts; choose current signing mechanisms per organizational policy.
