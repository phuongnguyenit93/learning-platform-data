# Cleaning Up Builders, Cache, and Credentials After a Build

## 1. Context, Objectives, and Scope

A successful **docker buildx build** command does not mean every build trace has vanished. Builders can retain source code, dependencies, intermediate layers, and cache mounts; CI runners can retain SSH agents, tokens, registry login configs, temporary files, and logs. Cache exported to a registry or other storage service follows a separate lifecycle from cache on the build machine.

In the **Build Security** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module, post-build cleanup is a container supply-chain control. It complements secure image design, secret management, SBOMs, vulnerability scanning, and registry protection before workloads run under privilege restrictions, Pod/Kubernetes policies, and runtime monitoring. The goal is limiting residual data and permissions after each image build while retaining exact evidence needed for traceability.

After this lesson, you can:

1. Identify where build resources persist: images, builders, local/remote caches, runners, and credential stores.
2. Inventory builders before cleaning up and choose scoped commands over broad deletions.
3. Distinguish **docker buildx prune**, **docker builder prune**, **docker buildx rm**, **docker image rm**, and registry retention.
4. Manage lifecycles of SSH agents, BuildKit secrets, registry login tokens, and temporary credential files.
5. Design CI cleanup using **trap/finally**, covering failure and runner interruption cases.
6. Practice with dummy secrets on a dedicated builder, verify cache handling, and confirm final artifacts lack mounted secrets.

**Important limit:** Cache pruning cannot undo secrets that already leaked into images, logs, or registries. When credentials are exposed, revoke/rotate them at the issuing system and remediate related copies.

## 2. Traces Left After a Build

Example pipeline: runner checks out repository → BuildKit fetches private dependencies → builds image → exports cache → scan/SBOM → pushes to registry. Each component follows its own retention policy.

~~~mermaid
flowchart TD
    A["CI Runner<br/>workspace, SSH agent, Docker config"] --> B["BuildKit builder<br/>layers, metadata, cache mounts"]
    B --> C["Final image<br/>local Docker Engine"]
    B --> D["Registry cache / CI cache / object storage"]
    C --> E["Registry holding image, SBOM, attestation"]
    A --> F["CI logs and artifacts"]
    D --> G["Separate retention, read rights, and deletion workflows"]
    E --> G
    F --> G
~~~

| Storage location | Data potentially remaining | Post-build control |
| --- | --- | --- |
| **Final image** | Binaries, configs, layers, mistakenly COPYed files, ENV | Scan filesystem/image metadata, replace artifact if exposed |
| **BuildKit builder** | Source/dependencies, intermediate layers, cache mounts | Manage ownership, GC/prune per builder, remove dedicated builders |
| **Docker image store** | Images from **--load**, local tags and layers | Remove unneeded local images specifically |
| **Remote cache** | Cache exported via **--cache-to** | Access control, TTL, backend-specific inspection/deletion |
| **Registry image** | Manifests, blobs, tags/digests, SBOMs, provenance | Retention, registry policy, handling replicas and backups |
| **Runner/workspace** | Checkout, temp files, Docker configs, secret variables | CI isolation, cleanup, secret management |
| **SSH agent / credential helper** | Keys held by agent, session login tokens | Close job session, logout, revoke if exposed |
| **CI logs, artifacts** | Command outputs, paths, URLs holding tokens | Masking, restricted viewers, retention, and incident handling |

Key point: **BuildKit secret mounts** and **SSH mounts** appear only inside the authorized **RUN** instruction, yet *programs inside RUN can still copy secrets to files, print tokens to logs, or embed private data in outputs*. When that happens, images or caches can retain sensitive data despite properly configured mounts.

Pruning local cache does not delete remote cache. Removing local images does not remove pushed images. **docker logout** does not invalidate live tokens at the registry. Every location must be checked separately.

## 3. Decision Workflow Before Cleaning Up

### 3.1. Ownership and Scope

Before running cleanup commands, verify:

- Does the builder belong to one job, one project, a team, or multiple teams? Is the driver **docker**, **docker-container**, **kubernetes**, or remote?
- Are other builds, scans, tests, or deployments currently using that builder, image, or cache?
- Was cache exported to a registry, CI cache service, or object storage?
- Which image tags/digests must be retained for deployment, rollback, investigation, or SBOM cross-checking?
- Were the agent, Docker config, and secret files created by this job or shared by a user/machine?

**Operational principle:** For isolated jobs, destroy dedicated resources immediately once no longer needed. For shared builders, enforce scheduled GC, size quotas, retention limits, and clear owners; never prune while critical builds are active.

### 3.2. Prevent Secrets from Entering Layers in the First Place

Incorrect approach:

~~~dockerfile
# WRONG: private key risks persisting in layers/cache.
COPY id_ed25519 /root/.ssh/id_ed25519
RUN git clone git@github.com:ORG/private-repo.git
RUN rm /root/.ssh/id_ed25519

# WRONG: build ARG/ENV are not safe channels for secrets.
ARG REGISTRY_TOKEN
ENV REGISTRY_TOKEN=$REGISTRY_TOKEN
~~~

Deleting files in a later **RUN** does not remove contents from the preceding **COPY** layer. History, caches, or exported artifacts may still hold the data.

Replace with temporary mechanisms:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS fetch
RUN apk add --no-cache git openssh-client

# This file must hold independently verified host keys.
COPY build-ssh/known_hosts /etc/ssh/ssh_known_hosts

RUN --mount=type=ssh,id=default,required=true \
    git clone --depth 1 git@github.com:ORG/private-repo.git /work

FROM alpine:3.21
# Copy only built artifacts, never private keys or Git caches.
COPY --from=fetch /work/dist/app /app
ENTRYPOINT ["/app"]
~~~

~~~bash
# Agent on build machine/CI supplies authorized keys.
docker buildx build --ssh default -t private-app:local .
~~~

This Dockerfile is a structural example: the repository and **/work/dist/app** must exist in a real project. Host key fingerprints must be verified over trusted channels; never blindly trust **ssh-keyscan** output. The **fetch** stage can still retain private source in cache even though the final image receives only the artifact.

For HTTPS tokens, use **RUN --mount=type=secret** and **docker buildx build --secret**. Never put tokens in **ARG**, **ENV**, URLs, loggable command lines, build contexts, or version-controlled files.

## 4. Inventorying Builders and Cache Usage

### 4.1. Viewing Builders, Drivers, and Cache

~~~bash
# List builders and drivers.
docker buildx ls

# Details of an authorized managed builder.
docker buildx inspect --builder team-builder

# Summarize cache records inside the specific builder.
docker buildx du --builder team-builder

# Summarize images, containers, volumes, and build cache on local Docker Engine.
docker system df -v
~~~

**team-builder** is a placeholder name. **docker buildx du** reports the targeted builder's cache and reclaimable space. **docker system df -v** measures only the local Docker Engine connected to the CLI; it cannot substitute for reports from remote BuildKit, registry caches, or object storage.

Selection table:

| Tool | Scope | When to use |
| --- | --- | --- |
| **docker buildx prune --builder NAME** | Cache of a single Buildx builder | Team/job knows the exact builder and cache policy |
| **docker builder prune** | Docker builder cache managed by local Engine | Machine relies solely on the Docker daemon's corresponding cache |
| **docker buildx rm NAME** | Named Buildx builder instance | Ephemeral builder owned by a finished job |
| **docker image rm IMAGE:TAG** | Image in local Docker image store | Removing unneeded test/local images |
| **docker system prune** | Multiple local Docker resource types | Planned host maintenance with clear owner |

Never run **docker system prune -a --volumes** by default after every build. Its scope reaches beyond builder cache and can wipe images/volumes/containers needed by others.

### 4.2. Age-Based Cache Pruning on Shared Builders

~~~bash
# Check beforehand.
docker buildx du --builder team-builder

# Example: reclaim matching cache older than 7 days.
docker buildx prune \
  --builder team-builder \
  --filter "until=168h" \
  --force

# Check again afterward.
docker buildx du --builder team-builder
~~~

**--force** skips interactive confirmation; use in automation only when builder name, scope, and GC schedule are approved. **until=168h** filters by cache age without guaranteeing newer or in-use cache is removed. Pruning generally causes subsequent builds to re-download dependencies or rebuild layers; balance disk space, security, and performance.

For local Docker Engine you can use:

~~~bash
docker builder prune --filter "until=168h"

# --all expands scope to unused cache; apply when impact is understood.
docker builder prune --all --filter "until=168h"
~~~

These two commands do not replace pruning/removing separate Buildx builders on other drivers or daemons. For long-lived builders, consider configuring BuildKit garbage collection limits by disk size and record age, paired with disk monitoring.

### 4.3. Removing Ephemeral CI Builders

One resource-isolation method is creating a uniquely named builder for a single job and deleting that exact builder afterward:

~~~bash
# Pick a unique name, ensuring no collision with existing builders.
docker buildx create \
  --name ci-build-1234 \
  --driver docker-container

docker buildx inspect --builder ci-build-1234 --bootstrap

docker buildx build \
  --builder ci-build-1234 \
  --load \
  -t demo:local \
  .

# After the build and steps needing the builder:
docker buildx rm ci-build-1234
~~~

With the **docker-container** driver, removing the builder typically removes the Buildx-managed container/state unless configured to retain state. Still check for leftover resources, especially if the builder used external volumes, failed cleanup, or used remote caches. Never delete a builder shared by multiple active jobs.

**--load** imports the final image into the Docker image store, so **docker buildx rm** does not remove that local image. If the image was purely for testing, untag/remove it explicitly with **docker image rm** when no longer needed.

## 5. Limiting Risks from Local and Remote Cache

### 5.1. Private Source Code in Intermediate Layers

Example:

~~~dockerfile
FROM golang:1.24 AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN --mount=type=ssh,required=true go mod download
COPY . .
RUN go build -o /out/app ./cmd/app
~~~

SSH keys are not automatically copied into layers when forwarding is configured properly. However, caches from **go mod download** and build stages can retain private modules or source code. A minimal runtime image restricts *final* contents only—it does not erase build-stage caches.

Cache mounts can retain data too:

~~~dockerfile
RUN --mount=type=cache,target=/root/.cache/go-build \
    go build ./...
~~~

**type=cache** is designed to persist data across builds; never store tokens/SSH keys inside it. Assess whether private dependencies or build outputs enter the mount and restrict builder access accordingly.

### 5.2. Registry Cache Has an Independent Lifecycle

Example cache export/import syntax:

~~~bash
docker buildx build \
  --cache-to type=registry,ref=registry.example.com/team/app:buildcache,mode=max \
  --cache-from type=registry,ref=registry.example.com/team/app:buildcache \
  -t registry.example.com/team/app:1.0 \
  --push \
  .
~~~

**mode=max** can export more intermediate results, raising cache efficiency while increasing the risk of distributing layers containing private source/dependencies to places others can read. This is an example for risk analysis, not a default setting for every pipeline. **mode=min** narrows exported contents relative to **mode=max**, yet still requires reviewing final layers and access controls.

When using remote cache, record:

1. Exact reference/tag/bucket/cache key and owner.
2. Groups holding read, write, overwrite, and delete permissions.
3. Sensitive contents that may appear in intermediate layers.
4. TTL/retention, backups, replicas, and backend garbage collection mechanics.
5. How actual cache deletion is verified; untagging does not always immediately purge blobs.

Never assume local **docker buildx prune** deletes **type=registry**, **type=gha**, or object storage caches. Deletion requires tools/policies specific to each backend. Caches shared between trusted branches and untrusted pull requests must be access-isolated.

### 5.3. Reference Retention Policy

| Environment | Approach |
| --- | --- |
| Ephemeral runner | Destroy dedicated builder post-job; remote cache follows independent policy |
| Team-wide builder | Cap size and record age; scheduled GC with alerts |
| Repo with sensitive dependencies | Dedicated builder/cache, restricted read rights, consider skipping intermediate cache exports |
| Incident investigation | Retain evidence with time bounds, access control, delete per investigative workflow |

Numbers like 24 hours or 7 days are illustrative only. Retention must match build reproducibility needs, rollback capability, cost, and organizational rules.

## 6. Cleaning Up SSH Agents, BuildKit Secrets, and Registry Credentials

### 6.1. SSH Agents: Temporary Sockets Do Not Mean the Agent Stopped

**RUN --mount=type=ssh** grants a socket only during the mounted instruction; the agent can still remain running on the build/CI machine. Distinguish:

- **Dedicated agent spawned by CI job:** terminate when the job ends, ensuring runner/workspace cleanup.
- **Shared developer agent:** never kill the agent or run **ssh-add -D** when doing so could wipe identities used by other tasks or the user.
- **Platform-managed agent/secret manager:** terminate sessions via platform mechanics and revoke permissions as needed.

Shell example for a *job-dedicated* agent:

~~~bash
set -euo pipefail
eval "$(ssh-agent -s)"

cleanup_agent() {
  # Terminate solely the agent started by this exact job.
  ssh-agent -k >/dev/null 2>&1 || true
}
trap cleanup_agent EXIT

# Key file provided by secret manager/runner, outside Git.
ssh-add "$CI_DEPLOY_KEY_FILE"

docker buildx build --ssh default --load -t private-app:ci .
~~~

Never enable **set -x**, never print private keys, and never place key files in the Docker context. If a job creates a temporary key file itself, manage/delete that file in dedicated cleanup. **ssh-agent -k** does not revoke keys on the Git server: if a key leaked, revoke the deploy key and issue a new one.

### 6.2. BuildKit Secret Mounts

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS build
RUN --mount=type=secret,id=api_token,required=true \
    sh -eu -c 'test -s /run/secrets/api_token; echo "secret mount available"'
~~~

~~~bash
# CI_API_TOKEN must come from the runner's secret manager.
docker buildx build \
  --secret id=api_token,env=CI_API_TOKEN \
  -t my-app:ci \
  .
~~~

Secret mounts do not automatically become layers and are unmounted by BuildKit after **RUN**. You do not need **rm /run/secrets/api_token** to "delete the secret mount." What must be governed are the source file/variable on the runner, outputs created by commands, build caches, and logs.

Changing a secret does not automatically invalidate a step's cache. If the secret affects outputs, explicitly design cache invalidation using **non-sensitive** signals or limit caching on relevant steps. Never pass secrets in build arguments merely to force cache misses.

### 6.3. Docker Login and Authentication Config

**docker login** stores credentials via a credential helper or Docker client configuration. Without a helper, auth data in **config.json** may be merely base64-encoded, not securely encrypted. Shared runners should never write a job's login credentials into shared config files.

Pattern using temporary **DOCKER_CONFIG**:

~~~bash
set -euo pipefail

registry="registry.example.com"
tmp_docker_config="$(mktemp -d)"
export DOCKER_CONFIG="$tmp_docker_config"

cleanup_login() {
  docker logout "$registry" >/dev/null 2>&1 || true
  if [[ -n "$tmp_docker_config" && -d "$tmp_docker_config" ]]; then
    rm -rf -- "$tmp_docker_config"
  fi
}
trap cleanup_login EXIT

printf '%s' "$CI_REGISTRY_PASSWORD" |
  docker login "$registry" \
    --username "$CI_REGISTRY_USER" \
    --password-stdin

# Build/push tailored to your pipeline.
~~~

**--password-stdin** keeps passwords out of command-line arguments. The snippet uses Bash and a job-created temporary directory; **rm -rf** is restricted solely to that directory. Never replace it with deleting all of **~/.docker**, which could break someone else's login session. If your organization uses an external credential helper, understand where it stores credentials and clear them using its mechanism.

**docker logout** removes auth from the local client; it does not necessarily revoke tokens at the registry/IdP. If a credential actually leaked, rotate/revoke it at the issuing authority. Prefer short-lived, repository-scoped tokens over shared admin accounts.

### 6.4. Workspace, Logs, and Environment Variables

Post-build, inspect checkouts, **.env**, config files, logs, artifacts, and runner caches:

- Use **.dockerignore** to keep secret files out of build contexts; configure matching ignore rules for CI artifact uploads.
- Never write token-bearing URLs, environment dumps, auth files, or sensitive command traces to build logs.
- Use ephemeral directories/runner secret managers. Minimize secrets touching persistent disks.
- **unset CI_API_TOKEN** removes a variable from the current shell, yet does not clear copies already held in child/other processes, logs, snapshots, or caches.
- On reused runners, rely on CI platform isolation/cleanup; avoid deleting workspaces not owned by the job.
- Normal file deletion does not guarantee erasing copies on SSDs, copy-on-write filesystems, or backups. Once a secret leaks, revoking permissions remains mandatory.

## 7. Cleanup Framework in CI/CD

A secure pipeline should follow this flow:

~~~mermaid
flowchart LR
    A["Least privilege, dedicated builder"] --> B["Build with SSH/secret mounts"]
    B --> C["Tests, SBOM, scan, policy gates"]
    C --> D["Push valid image to registry"]
    D --> E["Finally: logout, stop agent, remove builder/temp files"]
    E --> F["Cleanup evidence and remote retention"]
~~~

A Bash skeleton for a **single-job dedicated Linux runner**:

~~~bash
#!/usr/bin/env bash
set -euo pipefail
set +x

registry="registry.example.com"
builder="ci-$CI_JOB_ID"
tmp_docker_config="$(mktemp -d)"
export DOCKER_CONFIG="$tmp_docker_config"
builder_created=0

cleanup() {
  if (( builder_created == 1 )); then
    docker buildx rm "$builder" >/dev/null 2>&1 || \
      echo "WARN: builder cleanup failed: $builder" >&2
  fi

  docker logout "$registry" >/dev/null 2>&1 || true

  if [[ -n "$tmp_docker_config" && -d "$tmp_docker_config" ]]; then
    rm -rf -- "$tmp_docker_config"
  fi
}
trap cleanup EXIT

# CI_JOB_ID must be unique and contain no invalid characters.
docker buildx create --name "$builder" --driver docker-container
builder_created=1

printf '%s' "$CI_REGISTRY_PASSWORD" |
  docker login "$registry" \
    --username "$CI_REGISTRY_USER" \
    --password-stdin

# Build with CI secret, never passing secret values via Dockerfile ARG/ENV.
docker buildx build \
  --builder "$builder" \
  --secret id=repo_token,env=CI_REPO_TOKEN \
  -t "$registry/team/app:$CI_COMMIT_SHA" \
  --push \
  .

# For production, sequence build -> scan/SBOM -> policy -> push;
# this example illustrates only credentials, builders, and cleanup.
~~~

**Explanation:**

1. **builder_created** ensures cleanup removes only a builder the job successfully created. In real CI, verify unique builder names and permissions against the corresponding daemon.
2. **trap EXIT** runs on normal shell exit, including many shell errors. It is not guaranteed to run on **SIGKILL**, machine/runner crashes, or forced disconnects; use ephemeral runners or TTL-based orphan resource sweepers.
3. If **docker buildx rm** fails, log a warning and trigger monitored/controlled retries; never report cleanup as PASS while the builder still exists.
4. The template assumes no dedicated SSH agent is used. If the job spawns an agent, stop it inside **cleanup**—never touch shared agents.
5. Pushed images and remote caches persist per registry retention. Separate registry GC workflows from local cleanup.
6. When pre-push scanning is required, export artifacts for scanning from the builder/staging per CI strategy; never use this illustrative script as a complete production pipeline.

## 8. Hands-On Lab: Isolated Builder, Dummy Secret, Cache Cleanup

**Objective:** Verify scoped secret mounts, confirm the final image retains no secret mount, prove builds fail when secrets are absent, and remove the lab builder. Requires no real Git or registry accounts.

**Prerequisites:** Working Docker Engine and Buildx, Bash, and permission to create builders. Work in an isolated lab directory containing one **Dockerfile**. Pick an unused builder name; the example below uses **cleanup-lab-010**.

### 8.1. Lab Dockerfile

~~~dockerfile
# syntax=docker/dockerfile:1

FROM alpine:3.21 AS build
WORKDIR /work

# Check only that secret mount exists; never print or write secret value.
RUN --mount=type=secret,id=demo_token,required=true \
    sh -eu -c 'test -s /run/secrets/demo_token; mkdir -p /out; printf "%s\n" "artifact-ok" > /out/result.txt'

FROM alpine:3.21
COPY --from=build /out/result.txt /app/result.txt
CMD ["cat", "/app/result.txt"]
~~~

### 8.2. Build with Dedicated Builder and Non-Secret Marker

~~~bash
docker buildx create \
  --name cleanup-lab-010 \
  --driver docker-container

docker buildx inspect --builder cleanup-lab-010 --bootstrap

# Never use real credentials in this lab.
export DEMO_TOKEN="LAB_NON_SECRET_MARKER_010"

docker buildx build \
  --builder cleanup-lab-010 \
  --secret id=demo_token,env=DEMO_TOKEN \
  --progress=plain \
  --load \
  -t cleanup-lab:local \
  .

docker run --rm cleanup-lab:local
~~~

**Expected result:** container prints **artifact-ok**. The demo value is neither printed by the Dockerfile nor COPYed into the final image. **--load** creates a local image independent of cache inside the builder.

### 8.3. Verification and Negative Test

~~~bash
docker image inspect cleanup-lab:local \
  --format '{{json .Config.Env}}'

docker image history --no-trunc cleanup-lab:local

# Final image uses Alpine so /bin/sh is present for inspection.
docker run --rm --entrypoint sh cleanup-lab:local \
  -eu -c \
  'test -s /app/result.txt; test ! -e /run/secrets/demo_token; test ! -e /root/.docker/config.json'

# Disable cache and omit secret: required=true step must FAIL.
docker buildx build \
  --builder cleanup-lab-010 \
  --no-cache \
  --progress=plain \
  --load \
  -t cleanup-lab:no-secret \
  .
~~~

Building without **--secret** must fail at **RUN --mount=type=secret,id=demo_token,required=true**. That is the expected outcome. If it fails earlier due to networking or base image issues, fix the environment and re-evaluate.

Not seeing the marker in **inspect/history** is only a supporting signal—it does not prove caches/logs lack secrets. For real images, combine Dockerfile reviews, image filesystem scans, cache export controls, and CI log reviews.

### 8.4. Clean Up Exact Lab Resources

~~~bash
# Inventory lab-only cache before reclaiming.
docker buildx du --builder cleanup-lab-010

# Prune solely the lab builder after tests finish.
docker buildx prune --builder cleanup-lab-010 --force

# Delete the lab builder without touching anyone else's builders.
docker buildx rm cleanup-lab-010

# --load created an image in Docker Engine: clean it up separately.
docker image rm cleanup-lab:local

# Unset the dummy variable in the current shell.
unset DEMO_TOKEN
~~~

If **cleanup-lab-010** already existed before starting, do not delete that builder. Choose a fresh unique name and use it consistently. If cleanup fails, inspect errors and remaining resources before marking the lab complete.

| Check | Evidence | Expected |
| --- | --- | --- |
| Build with secret | Output of **docker buildx build --secret** | Succeeds |
| Build missing secret | Output of **--no-cache** without **--secret** | Fails at RUN requiring secret |
| Final image | **docker run ... test** | No **/run/secrets/demo_token** |
| Builder cache | **docker buildx du** before prune | Identifies lab builder cache |
| Builder removal | **docker buildx ls** after **rm** | Lab builder name gone |
| Local image | Check Docker image store | **cleanup-lab:local** removed |
| Real secrets | Review Dockerfile/commands | None used in lab |

## 9. Verifying Cleanup Outside the Lab

**Builders and local image store:**

~~~bash
docker buildx ls
docker system df -v

# Run only while team-builder still exists.
docker buildx du --builder team-builder
~~~

If an ephemeral builder was deleted, confirm its name no longer appears in **docker buildx ls**. Never run **docker buildx du** on a deleted builder and treat a "builder not found" error as a disk-usage report.

**Job agent and Docker config:** verify the dedicated agent stopped, the temporary **DOCKER_CONFIG** directory is gone, and temporary job token files are removed; never print private key files or auth configs into logs. Once the agent stops, **ssh-add -l** may report it cannot reach the agent, yet that does not prove the key was revoked on the Git server.

**Final image:** inspect image manifest/config, filesystem, history, and secret scan results. These commands are meaningful only when the image sits in the local image store:

~~~bash
docker image history --no-trunc my-app:tested
docker image inspect my-app:tested
~~~

Never rely solely on **history**: secrets written as files may not show in metadata. For images only in a registry, use tools that inspect images from the registry.

**Remote cache and registry:** check cache keys/references, artifacts/tags/digests, permissions, retention schedules, and replica deletion status via backend UIs/APIs. No single local Docker command verifies all of these systems.

**CI logs/artifacts:** audit secret masking, viewer limits, retention periods, and pipeline records. Cleanup evidence should record job ID, builder ID, success/failure status, and owners handling remaining items—never log secret values.

## 10. If Credentials or Source Code Already Leaked into Cache

When private keys, tokens, or internal source are found written into layers/cache, follow incident response procedures:

1. **Scope:** collect build ID, commit, builder, cache backend, image digest, registry, logs, and relevant timeframe.
2. **Cut access:** revoke or rotate credentials at the issuing system; restrict read access on suspect artifacts. Never delay revocation waiting for pruning.
3. **Trace origin:** locate **COPY**, **ARG**, **ENV**, secret-printing scripts, URL tokens, and **--cache-to** commands capable of exporting layers.
4. **Fix design:** switch to SSH/secret mounts, separate stages, drop secret logging, scope credentials, and keep untrusted scripts off agents.
5. **Rebuild:** use fresh credentials, pin dependencies, scan vulnerabilities, and verify SBOM and new images before deployment.
6. **Purge old artifacts:** clean local builders/caches, registry images, remote caches, CI artifacts/logs, and replicas/backups per each system's capabilities/workflows. Untagging does not guarantee immediate blob deletion.
7. **Retain evidence and prevent:** document decisions, cleaned locations, revoked credentials, verification results, and add policies preventing recurrence.

**Scenario:** A registry token was passed via **ARG** and the image was pushed. Removing `ARG` and pruning a laptop neither revokes the token nor removes the image in the registry. You must revoke the token, fix the Dockerfile, rebuild, replace artifacts, and clean up the registry/remote cache/logs per incident scope.

## 11. Post-Build Security Cleanup Runbook Checklist

### Before the Build

- [ ] Builder has an owner, unique name if per-job, and retention policy if shared.
- [ ] Tokens/SSH deploy keys hold least privilege and appropriate lifetimes.
- [ ] Secrets supplied via secret manager/agent; never placed in **ARG/ENV**, Git, or Docker context.
- [ ] **known_hosts** verified; **.dockerignore** excludes sensitive files appropriately.
- [ ] Local/remote caches have data classification, read permissions, TTLs, and size thresholds.

### During the Build

- [ ] Secret/SSH mounts open solely inside **RUN** steps that need them; use **required=true** where appropriate.
- [ ] Never print secrets, sensitive env vars, or token-bearing URLs to logs.
- [ ] Dependencies pinned; restrict untrusted scripts while agent is active.
- [ ] Multi-stage build carries solely essential runtime components into final image.
- [ ] Evaluated risks of exporting intermediate cache, especially with **mode=max**.

### After the Build

- [ ] Tests, SBOM, scan/policy gates completed and artifact digest recorded for traceability.
- [ ] Logged out of registry inside temporary Docker config, stopped dedicated agent, and deleted temporary credential files.
- [ ] Deleted dedicated builder or verified cache is governed by shared builder's GC policy.
- [ ] Managed local images, remote caches, and registries per each store's retention.
- [ ] Verified final image lacks secret/SSH sockets and logs show no token leaks.
- [ ] Cleanup failures trigger alerts; plan exists to sweep orphaned resources after crashes.
- [ ] If secrets leaked, triggered rotation/revocation and investigated all copies.

## 12. Self-Check and Extended Exercises

**Question 1.** Why does deleting a local builder not guarantee a **--cache-to type=registry** cache was deleted?

*Hint:* Two independent storage backends with separate ACLs and retention.

**Question 2.** Why don't you need **RUN rm /run/secrets/token** when using BuildKit secret mounts, yet still need credential cleanup post-build?

*Hint:* The mount is temporary; runner-side credential sources and any copies created by programs can persist longer.

**Question 3.** When **docker logout** succeeds yet a token already leaked into CI logs, what step is still missing?

*Hint:* Logout cleans only client-side auth; the server-side token may still be valid, requiring revocation/rotation and log remediation.

**Question 4.** Why is **--cache-to ...,mode=max** more sensitive in projects with private dependencies?

*Hint:* Cache can hold intermediate layers differing from the minimized final image.

**Scenario exercise:** A team runs shared runners whose disks frequently fill up. Someone proposes running **docker system prune -a --volumes -f** after every job. Draft an alternative runbook: how to inventory builders/caches, identify owners, configure age/size GC policies, manage job-dedicated builders, log in to registries via temporary **DOCKER_CONFIG**, and track remote caches. Specify metrics and evidence proving cleanup succeeded without disrupting other teams' builds.

## 13. Takeaways

- Images, builders, local caches, remote caches, registries, runners, and credential stores are **distinct storage locations**; cleanup must happen properly at each.
- Inventory with **docker buildx ls/du**, prune builders with clear owners, remove dedicated builders, and untag/delete unneeded local images.
- **SSH forwarding** and **secret mounts** keep keys/tokens out of layers, yet cannot stop scripts from writing secrets to logs or caches.
- Stopping agents, logging out, and deleting temp files are operational steps; once credentials leak, **revoking/rotating at the issuing authority** is mandatory.
- Responsible cleanup, retention, and verifiable evidence help protect the entire build, distribution, scanning, SBOM, registry, and container runtime lifecycle.
