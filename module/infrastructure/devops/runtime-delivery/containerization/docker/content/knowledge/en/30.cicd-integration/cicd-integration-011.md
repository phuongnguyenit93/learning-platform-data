# Cleaning Up CI Job Resources Without Affecting Other Work

## 1. CI finishes, yet the Docker host keeps filling up: what is the real problem?

A CI runner is shared across multiple workloads: pipeline A builds an API, pipeline B runs integration tests against a database, and pipeline C publishes images. Each job can create containers, networks, image tags, temporary volumes, and cache. If a job ends without cleanup, the Docker host can run out of disk space, exhaust subnets/IPs, or leave unmanaged resources behind. Yet a command that cleans up “everything unused” can destroy another job’s cache or delete data that still needs to be retained.

Dangerous example on a shared runner:

```bash
# ANTI-PATTERN: do not run on a shared runner.
docker system prune -a --volumes --force
```

The command above does not know which containers or volumes belong to **the job that just finished**. A resource judged “unused” at cleanup time is not necessarily safe to delete. Another job might be about to use cached image layers, a temporary volume might hold uncollected artifacts, or a service might be mid-replacement of its containers.

**Principle:** cleanup is an action driven by **ownership and lifecycle**, not merely by whether Docker considers a resource “unused”.

Within module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, this lesson connects the Docker Engine, containers/networks/volumes, BuildKit cache, Compose, and CI/CD workflows so runners stay clean in a way that is **controlled, evidenced, and non-disruptive to other work**.

### 1.1. Learning objectives

After this lesson, learners can:

1. Distinguish Docker resources created by a single job from shared resources.
2. Design a unique namespace/identity per CI run to prevent collisions between parallel jobs.
3. Use `docker compose -p` to manage containers/networks per project and clean up within the exact scope.
4. Write a shell `trap` that cleans up even when tests fail while preserving the exit code.
5. Remove containers created with `docker run` using verified IDs/labels rather than generic names.
6. Understand why images, named volumes, build cache, and Buildx builders require different policies.
7. Handle killed/timed-out jobs and orphaned resources without touching running jobs' resources.
8. Design safer shared runners through Engine separation, access control, and auditing.

### 1.2. One small change can impact many pipelines

```mermaid
flowchart TD
    E["Shared Docker Engine"] --> A["Job A: compose project ci_A"]
    E --> B["Job B: compose project ci_B"]
    E --> C["Job C: buildx builder / cache"]
    E --> S["Shared image cache / base images"]
    A --> AC["Containers + network A"]
    B --> BC["Containers + network B"]
    C --> CC["Build artifacts / cache C"]
    D["Job A Cleanup"] --> AC
    D -.->|"Must not delete"| BC
    D -.->|"Must not prune"| CC
    D -.->|"Must not prune"| S
```

If each job has its own short-lived Engine/VM/runner, the entire VM can be destroyed once artifacts are collected; that provides strong isolation. When multiple jobs share a Docker daemon, stricter **identification and ownership rules** are required.

## 2. Distinguish three resource categories before deciding to delete

| Category | Examples | Who decides cleanup? | Recommended handling |
|---|---|---|---|
| **Job-owned only** | Test containers, dedicated Compose network, dedicated temporary files, named volume created solely for the job | Job owner / CI orchestrator | Clean up when the job finishes after collecting evidence |
| **Shared** | Base image layers, Docker daemon, registry mirror, shared builder BuildKit cache, shared network | Runner / platform administrator | Manage via dedicated retention/quota/GC policies; do not let a single job prune them |
| **External/persistent** | Shared database volume, pushed registry artifacts, external network, secret store, Docker socket | Service owner / platform / security | Do not delete on job lifecycle unless there is an explicit contract and approval |

### 2.1. A resource “not used by any container” is not necessarily job-owned

An image layer not referenced by any container at inspection time may be cache that speeds up builds for other jobs. A named volume not currently mounted may contain test data saved for debugging. Therefore:

- **`docker image prune`** looks for unreferenced images according to prune semantics without filtering by CI job owner.
- **`docker volume prune`** can delete volumes not currently used by a container without understanding a project's retention contract.
- **`docker system prune`** spans multiple resource types and should not be a job's default cleanup step on a shared Engine.
- **`docker builder prune` / `docker buildx prune`** can affect cache serving multiple builds.

These commands belong in **managed, centralized GC**, not as a replacement for job-scoped cleanup.

### 2.2. Mind resources outside Docker

CI can create:

- Git working directories/checkouts and artifacts.
- Pushed container registry tags.
- Credential files, Unix sockets, or SSH agents.
- Cloud test databases, buckets, tunnels, or ephemeral environments.
- Local port reservations, firewall rules, or temporary DNS entries.

`docker compose down` does not remove resources outside the Docker project. Each category must have an owner, a collection/retention policy, and its own cleanup workflow. **Do not delete remote registry images just because a local job finished**: they may be actively deployed or used as release artifacts.

## 3. Minimum safety conditions for a cleanup operation

A deletion operation should pass five questions:

1. **Right Engine?** Does `docker context show` point to the intended daemon/runner rather than production or another remote host?
2. **Right owner?** Does the resource carry an ID/label/project name matching the job identity, and is that identity sufficiently unique?
3. **Right lifecycle state?** Has the job ended and have artifacts/logs been collected, with no concurrent operation still using the resource?
4. **Right resource type?** Ephemeral containers/networks differ from image cache, named volumes, and external networks.
5. **Recoverable / auditable?** Are backups or evidence preserved, are deletions logged, and are cleanup errors handled?

### 3.1. Check the Docker context at the start and end of the job

```bash
# Read-only commands.
docker context show
docker version
docker info --format \
  'Engine={{.Name}} Root={{.DockerRootDir}} OS={{.OSType}}'
```

If an operator uses a remote context, `docker compose down` affects the **remote Engine**. With Docker Desktop or rootless mode, you must also verify the actual daemon rather than inferring it from the current directory.

In CI, runners should pin the Docker endpoint via trusted configuration and **must not allow untrusted code to alter `DOCKER_HOST`, the context, or the Docker socket used by the cleanup phase**. On privileged runners, a job's cleanup must be isolated from untrusted code.

### 3.2. Use resource IDs; do not guess from collision-prone names

Names like `test-db`, `integration-api`, `tmp`, and `latest` can collide across jobs. If a script runs:

```bash
# ANTI-PATTERN: unknown which job owns this container.
docker rm -f test-db
```

then one job can delete a database currently used by another job.

Instead, use a unique job identifier, an isolated Compose project, or **the container ID recorded upon creation**. Filtering by labels is useful, but labels are metadata that any actor with Docker access can create or spoof; **labels are not a security boundary between users controlling the same daemon**.

### 3.3. Do not let a single job act as the whole Docker host’s “janitor”

Separate these responsibilities:

- **Job cleanup:** cleans up only the resources created within that specific job.
- **Runner garbage collection:** a separate process governed by TTL/quotas, with locking, checking whether jobs are still active, ownership, and retention.
- **Platform maintenance:** handles data-root, disk capacity, engine upgrades, shared cache, backups, and registry retention.

These are three distinct responsibilities. Do not push the second or third into the `after_script`/`post` shell block of every pipeline.

## 4. Unique identity for every CI run

A pipeline can be re-run, a job retried, multiple branches executed concurrently, or multiple projects hosted on the same runner. If all of them use the Compose project name `integration-tests`, job A’s cleanup can remove job B’s containers.

### 4.1. Build the project name from CI metadata

Concept:

```text
ci_<project-id>_<pipeline-id>_<job-id>_<attempt>
```

Illustrative examples:

```text
ci_42_1087_90021_1
ci_42_1087_90022_1
ci_42_1087_90021_2
```

These names differ across jobs and retries. The numbers above are purely illustrative and **must not be used as hardcoded identifiers on production runners**.

**Every CI provider exposes different metadata.** Some issue a distinct job ID per attempt, while others use a separate attempt counter; multiple CI installations can have overlapping numeric IDs. On runners shared across organizations, include a platform-allocated runner/CI namespace or an opaque unique ID provided by the orchestrator.

### 4.2. Normalize and validate instead of arbitrary string truncation

A Bash example for a CI provider using numeric IDs:

```bash
#!/usr/bin/env bash
set -euo pipefail

# The CI platform must supply validated values.
: "${CI_PROJECT_ID:?CI_PROJECT_ID required}"
: "${CI_PIPELINE_ID:?CI_PIPELINE_ID required}"
: "${CI_JOB_ID:?CI_JOB_ID required}"
: "${CI_RUN_ATTEMPT:=1}"

for value in "$CI_PROJECT_ID" "$CI_PIPELINE_ID" \
             "$CI_JOB_ID" "$CI_RUN_ATTEMPT"; do
  case "$value" in
    ""|*[!0-9]*) echo "CI ID must be numeric" >&2; exit 2 ;;
  esac
done

PROJECT="ci_${CI_PROJECT_ID}_${CI_PIPELINE_ID}_${CI_JOB_ID}_${CI_RUN_ATTEMPT}"
printf 'Compose project = %s\n' "$PROJECT"
```

The script intentionally **does not strip unexpected characters** and avoids collapsing two distinct identifiers into the same slug during normalization. When CI IDs are UUIDs or arbitrary strings, design dedicated canonicalization and uniqueness rules that enforce valid characters, length limits, and non-collision with other projects. A shortened hash may be used for compact names, provided collision risks are weighed and the original ID is retained in audit metadata.

### 4.3. Keep the same project name across the entire lifecycle

```bash
docker compose -p "$PROJECT" -f compose.ci.yaml up -d
docker compose -p "$PROJECT" -f compose.ci.yaml ps -a
docker compose -p "$PROJECT" -f compose.ci.yaml logs --tail=100
docker compose -p "$PROJECT" -f compose.ci.yaml down
```

Both `up` and `down` must use **the same `-p` flag and relevant Compose files**. If `up` runs under project A while `down` falls back to deriving the project name from a different directory, project A's resources stay behind or the script may affect an unintended project.

### 4.4. Add labels for auditing without turning labels into security controls

Docker Compose automatically attaches labels such as `com.docker.compose.project` and `com.docker.compose.service` to resources it creates. You can attach additional business labels for traceability:

```yaml
services:
  app:
    image: busybox:1.36
    labels:
      com.example.ci.owner: "integration-tests"
      com.example.ci.run-id: "${CI_RUN_ID:?CI_RUN_ID required}"
```

`CI_RUN_ID` must be issued and controlled by CI, not taken from arbitrary duplicate user-supplied values. The `com.example.ci.*` namespace is only an example; inside an organization, use a domain or identifier you actually own. Labels aid filtering and observability, but another job with Docker Engine access can still read or apply similar labels.

## 5. Docker Compose: lifecycle of CI project resources

Compose manages the resources it creates within a **project scope**. Inside an isolated project, the command:

```bash
docker compose -p "$PROJECT" -f compose.ci.yaml down
```

typically stops and removes containers and default networks created by the project. It **does not remove all images, builder caches, or named volumes**.

| Action | Primary scope | Risks / conditions |
|---|---|---|
| `docker compose -p P up -d` | Creates/starts services and networks of P | May conflict on host ports or external resources |
| `docker compose -p P stop` | Stops containers of P | Keeps containers/networks/volumes for debugging |
| `docker compose -p P down` | Stops/removes containers and networks managed by P | Named volumes are normally preserved |
| `docker compose -p P down -v` | Besides down, removes declared named volumes and anonymous volumes attached to containers per Compose semantics | Can cause **data loss**; use only when ownership/data policy is explicit |
| `docker compose -p P down --rmi all` | Besides down, removes images used by services | **Unreasonable as a default on a shared Engine**; caches/images may be shared |
| `docker compose -p P down --remove-orphans` | Also removes containers in the same project no longer defined in current config | Safe only when P is unique and you own the entire project |

Do not infer from “Compose created a resource” that you own a declared **external network/volume**. `external: true` means the resource has a lifecycle outside the project and should not be removed by the job.

### 5.1. Why prefer `down` over `docker system prune`?

`down` is aware of a single Compose project; an Engine-wide prune command does not know the job owner. When each job has a unique project name and does not implicitly rely on shared resources, `down` reduces the **blast radius**.

However, if you deliberately assign two jobs the same `-p` or use a static `container_name`, Compose project isolation breaks down. Safe cleanup starts at **resource creation time**, not when the cleanup command is invoked.

### 5.2. Avoid fixed `container_name` on shared runners

```yaml
# ANTI-PATTERN when multiple jobs run in parallel:
services:
  db:
    image: postgres:17-alpine
    container_name: test-db
```

Docker container names are Engine-level resources. Even across different Compose projects, `test-db` will collide. Let Compose generate names from the project, service, and replica, or—if there is a very specific need—use a platform-allocated per-job name.

**Do not switch to branch-based names** and treat them as unique: two pipelines on the same branch can still run concurrently.

## 6. Lab A — Two independent Compose jobs, cleaning A without affecting B

This lab is the core demonstration of the lesson. You will create **two separate Compose projects** on the same Docker Engine, run simple BusyBox containers, and then clean up one project. The outcome passes when the other project **remains running**.

### 6.1. Prerequisites and boundaries

- Use Docker Engine / Compose plugin in a learning environment; **do not run on production**.
- May require permission to pull `busybox:1.36` from Docker Hub on first run.
- Do not use `container_name`, do not declare `ports`, do not create volumes, and do not mount the Docker socket.
- Use the two names `ci_cleanup_demo_a` and `ci_cleanup_demo_b` **only if you are certain no existing project uses them**. In real CI systems, replace them with unique orchestrator-issued IDs as in Section 4.
- Do not modify Docker daemon configuration files and do not restart the Engine.

Create a dedicated lab directory:

```text
ci-cleanup-lab/
└── compose.ci.yaml
```

### 6.2. `compose.ci.yaml` file

```yaml
services:
  probe:
    image: busybox:1.36
    command: ["sh", "-c", "echo job-started; sleep 600"]
    labels:
      com.example.ci.kind: "cleanup-lab"
    networks:
      - private

networks:
  private: {}
```

`sleep 600` keeps the container running long enough to observe before and after cleanup. This is not an application needing liveness/healthchecks; the goal is simply to keep a demonstration process alive. No host port is bound, so there is no port conflict between projects A and B.

### 6.3. Preflight to avoid accidentally deleting an existing project

In the directory containing `compose.ci.yaml`:

```bash
docker context show
docker compose version

docker ps -a \
  --filter label=com.docker.compose.project=ci_cleanup_demo_a
docker ps -a \
  --filter label=com.docker.compose.project=ci_cleanup_demo_b

docker network ls \
  --filter label=com.docker.compose.project=ci_cleanup_demo_a
docker network ls \
  --filter label=com.docker.compose.project=ci_cleanup_demo_b
```

If either project already exists, **do not proceed with that name and do not run `down` to “clean up beforehand”**. Choose a different name under your control; in CI, require the platform to issue a unique project name.

These commands are solely an observation step. **Checking for non-existence is not an atomic lock**: if two concurrent jobs use the same name, both can pass preflight. Therefore a unique CI-run identity is mandatory and collision-prone name construction must be avoided.

### 6.4. Create both projects

```bash
docker compose -p ci_cleanup_demo_a -f compose.ci.yaml up -d
docker compose -p ci_cleanup_demo_b -f compose.ci.yaml up -d

docker compose -p ci_cleanup_demo_a -f compose.ci.yaml ps -a
docker compose -p ci_cleanup_demo_b -f compose.ci.yaml ps -a
```

Compose automatically names containers and networks based on the project, for example in an illustrative pattern:

```text
ci_cleanup_demo_a-probe-1
ci_cleanup_demo_b-probe-1
ci_cleanup_demo_a_private
ci_cleanup_demo_b_private
```

Actual names may vary by Compose version. Avoid writing scripts that rely on guessed naming patterns when project labels and the Compose CLI can be used directly.

### 6.5. Verify both are running

```bash
docker compose -p ci_cleanup_demo_a -f compose.ci.yaml logs probe
docker compose -p ci_cleanup_demo_b -f compose.ci.yaml logs probe

docker ps \
  --filter label=com.docker.compose.project=ci_cleanup_demo_a
docker ps \
  --filter label=com.docker.compose.project=ci_cleanup_demo_b
```

Expected: containers exist for both project A and project B, both logs show `job-started`, and the two projects remain separate. If pulling the image fails due to networking or the Docker Engine is not running, resolve that before evaluating cleanup.

### 6.6. Clean up only project A

```bash
docker compose -p ci_cleanup_demo_a \
  -f compose.ci.yaml down
```

The command is bounded by **`-p ci_cleanup_demo_a`**, with no wildcards or pruning.

Verify again:

```bash
docker ps -a \
  --filter label=com.docker.compose.project=ci_cleanup_demo_a
docker network ls \
  --filter label=com.docker.compose.project=ci_cleanup_demo_a

docker compose -p ci_cleanup_demo_b -f compose.ci.yaml ps -a
docker compose -p ci_cleanup_demo_b -f compose.ci.yaml logs --tail=10 probe
```

**PASS criteria:** A’s containers/networks are gone (within Compose-managed scope), while B’s container is still running or in its expected state if `sleep` elapsed. If B is gone, investigate name collisions, container self-termination timing, or an external cleanup task; do not immediately blame `down` without evidence.

### 6.7. Clean up project B after verification

```bash
docker compose -p ci_cleanup_demo_b \
  -f compose.ci.yaml down
```

Do not use `down -v` because this lab creates no volumes to delete. The `down` command here applies only to the projects you created in this exercise and must not be reused indiscriminately on a shared CI host running other jobs.

### 6.8. Lab evidence matrix

| Point in time | Project A | Project B | Conclusion |
|---|---|---|---|
| Before lab | Does not exist | Does not exist | No prior resources touched |
| After both `up -d` runs | Container/network A | Container/network B | Two independent resource groups |
| After project A `down` | A cleaned up | B still running / state unchanged | Cleanup stayed within scope |
| After project B `down` | No A remaining | B cleaned up | No Compose-managed lab resources left |

This lab only verifies containers and networks. **The BusyBox image may remain cached**, which is expected and not a sign of failed cleanup on a shared runner.

## 7. Lab B — Clean up on test failure while preserving the exit code

In CI, a failing test must fail the job **even if cleanup succeeds**. Conversely, a passing test where cleanup fails should not be reported as completely clean.

### 7.1. Why can the final command mask the original failure?

Incorrect pattern:

```bash
# ANTI-PATTERN in a script without proper error-handling controls:
run_integration_tests  # returns exit 17
docker compose down    # returns exit 0
# The script may exit 0 -> CI falsely reports PASS.
```

Another dangerous pattern: enabling `set -e` and then calling `up -d`; if a command fails before reaching `down`, partially created resources remain behind. Cleanup must be registered **before any operation that can create resources**.

### 7.2. CI script with trap and dedicated project identity

The snippet below assumes numeric ID variables are provided by CI and uses `compose.ci.yaml` from Section 6. Use Bash and run on an **authorized sandbox CI runner**. Do not run verbatim on a real shared runner before confirming project name uniqueness and the Docker context.

```bash
#!/usr/bin/env bash
set -Eeuo pipefail

: "${CI_PROJECT_ID:?}"
: "${CI_PIPELINE_ID:?}"
: "${CI_JOB_ID:?}"
: "${CI_RUN_ATTEMPT:=1}"

for value in "$CI_PROJECT_ID" "$CI_PIPELINE_ID" \
             "$CI_JOB_ID" "$CI_RUN_ATTEMPT"; do
  case "$value" in
    ""|*[!0-9]*) echo "Invalid CI identifier" >&2; exit 2 ;;
  esac
done

PROJECT="ci_${CI_PROJECT_ID}_${CI_PIPELINE_ID}_${CI_JOB_ID}_${CI_RUN_ATTEMPT}"
FILE=compose.ci.yaml

# On a shared Engine, the platform must guarantee uniqueness:
# if traces of a duplicate name appear, FAIL instead of running down to "clean up".
if [ -n "$(docker ps -aq \
    --filter "label=com.docker.compose.project=$PROJECT")" ] ||
   [ -n "$(docker network ls -q \
    --filter "label=com.docker.compose.project=$PROJECT")" ]; then
  echo "Project collision: $PROJECT" >&2
  exit 3
fi

cleanup() {
  original_rc=$?
  trap - EXIT
  set +e
  docker compose -p "$PROJECT" -f "$FILE" down --timeout 15
  cleanup_rc=$?
  if [ "$cleanup_rc" -ne 0 ]; then
    echo "Cleanup failed for $PROJECT; escalate to runner owner" >&2
    if [ "$original_rc" -eq 0 ]; then
      original_rc=70
    fi
  fi
  exit "$original_rc"
}

# Register trap before any container-creating command.
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

docker compose -p "$PROJECT" -f "$FILE" up -d
docker compose -p "$PROJECT" -f "$FILE" ps -a

# Smoke test must actually return non-zero on failure.
docker compose -p "$PROJECT" -f "$FILE" \
  exec -T probe sh -c 'test -x /bin/sh'

# Simulate failure only in the CI lab:
if [ "${SIMULATE_TEST_FAILURE:-0}" = "1" ]; then
  echo "Intentional test failure in isolated lab" >&2
  exit 17
fi

echo "CI checks passed"
```

**Key points to understand:**

1. `set -Eeuo pipefail` catches many shell errors; `trap cleanup EXIT` runs whenever the shell takes normal exit paths.
2. `cleanup()` captures `$?` **immediately**, preventing the cleanup command from overwriting the original status.
3. `down` targets only the fixed `PROJECT` and `FILE`; it never invokes prune or `down -v`.
4. When the test exits 17 and cleanup succeeds, the script still exits **17**.
5. When tests pass but cleanup fails, the script exits **70** so CI does not claim cleanup succeeded.
6. `trap INT/TERM` handles catchable termination paths, whereas **`SIGKILL`, power loss, node crashes, or hard timeouts can bypass traps completely**.
7. Preflight collision checks reduce risk but are **not atomic locks**. The platform must allocate unique project IDs rather than letting jobs guess names.

For CI providers with a separate after-job hook, that hook should still enforce this scope and report test vs. cleanup status clearly. Such hooks are not guaranteed to execute after a runner is forcibly terminated.

### 7.3. Verify both exit paths

In the lab environment, supply **truly unique** CI IDs under your control for a single test run (do not reuse an existing project). With `SIMULATE_TEST_FAILURE=0`, expect the job to pass and the project to be cleaned up. With `SIMULATE_TEST_FAILURE=1`, expect exit 17 while the project is **still cleaned up**.

Do not intentionally send `SIGKILL` to a live CI runner to test cleanup. Signal/crash testing belongs in a supervised sandbox; when a runner dies unexpectedly, cleanup responsibility falls to the orphan reclamation mechanism.

### 7.4. When should resources be kept for debugging instead of immediate cleanup?

Some pipelines support retaining containers or volumes for investigation, which requires:

- Explicit opt-in and approval when sensitive data is involved.
- Recording the job owner, retention deadline, project name, and reason.
- Restricting access to images, environment variables, logs, and volumes containing secrets.
- Enforced expiration and cleanup managed by the runner administrator.

Never allow a `KEEP_EVERYTHING=true` variable to be arbitrarily enabled by an untrusted PR on a shared runner indefinitely.

## 8. Cleaning up containers created by `docker run` instead of Compose

Not every CI job uses Compose. Some jobs simply invoke:

```bash
docker run -d --name job-test busybox:1.36 sleep 120
```

On a shared Engine, `job-test` can collide or already be in use by another job. Containers should be created with a **run identity** and their actual ID recorded.

### 8.1. Attach labels and save the container ID at creation time

```bash
# RUN_ID must be a unique ID generated/allocated by CI.
: "${RUN_ID:?RUN_ID required}"
case "$RUN_ID" in
  *[!a-zA-Z0-9_-]*|"")
    echo "Invalid RUN_ID" >&2
    exit 2
    ;;
esac

CONTAINER_ID=$(docker run -d \
  --label "com.example.ci.run-id=$RUN_ID" \
  --label "com.example.ci.kind=ephemeral-test" \
  --name "ci-$RUN_ID-probe" \
  busybox:1.36 sleep 120)

printf 'Created container: %s\n' "$CONTAINER_ID"
```

`docker run` returns the container ID when detached startup succeeds. If the command fails, `CONTAINER_ID` must not be treated as valid. The shell script must include lifecycle trap/cleanup logic similar to Section 7; if multiple containers are created, maintain a list of IDs rather than a single overwriting variable.

### 8.2. Verify ownership before deletion

Use only the `CONTAINER_ID` recorded by the job upon creation. Actual cleanup should verify that the container still exists and check the expected ownership label:

```bash
if docker container inspect "$CONTAINER_ID" >/dev/null 2>&1; then
  ACTUAL_RUN_ID=$(docker inspect "$CONTAINER_ID" \
    --format '{{index .Config.Labels "com.example.ci.run-id"}}')
  if [ "$ACTUAL_RUN_ID" = "$RUN_ID" ]; then
    docker rm -f "$CONTAINER_ID"
  else
    echo "Ownership mismatch; refuse deletion" >&2
    exit 4
  fi
fi
```

`docker rm -f` sends a kill signal to a running container; use it only when the container belongs to the job and its retention window has ended. A preferred alternative is graceful stop followed by remove per runbook, especially when a service needs to flush logs or artifacts:

```bash
# Use only on a container ID whose owner has been verified.
docker stop --time 10 "$CONTAINER_ID"
docker rm "$CONTAINER_ID"
```

If `stop` fails because the container has already exited, inspect its state and branch accordingly instead of falling back to wildcard removal. Always validate non-empty IDs before any deletion command.

### 8.3. Why never delete all containers matching a partial name?

```bash
# ANTI-PATTERN: can match another job's containers.
docker ps -aq --filter name=test | xargs docker rm -f
```

Filtering by `name=test` does not prove ownership. Even a generic label like `com.example.ci.owner=tests` can be shared by many jobs. You need a **unique** identifier cross-checked against the resource manifest created by the job, with deletion gated on ownership and lifecycle state.

### 8.4. Are both container ID and label necessary?

The ID selects the exact created object, while the label enables **intent verification and auditing**. Combining both is stronger than relying on names alone. Still, neither IDs nor labels can stop a malicious job that has full access to the Docker daemon: such a job can delete others' resources via the Docker API. Real security requires **Engine isolation or runner access controls**, not just tidy cleanup scripts.

## 9. Named volumes, anonymous volumes, bind mounts, and data to retain

Containers and networks can be cleaned up per project; data requires extra care. A volume containing a test database, uncollected artifacts, or retained fixtures is not the same as an exited container.

### 9.1. Each storage type has a different lifecycle

| Storage | Where typically created | Behavior on `compose down` | Safe handling |
|---|---|---|---|
| **Job-scoped named volume** | Compose `volumes` or `docker volume create` | Usually kept unless `-v` or explicit deletion is used | Verify owner and retention before deleting |
| **Anonymous volume** | `VOLUME` in an image or unnamed mount | Not removed automatically by plain `down`; hard to reattach by stable name | Avoid unnecessary creation; use explicit cleanup or ephemeral runners |
| **Bind mount** | Host path on the runner | `down` does not delete host directory contents | Managed by workspace/temp-dir owner and dedicated CI workspace cleanup |
| **tmpfs** | Files/directories stored in container temporary memory | Lost when container stops/is removed per runtime semantics | Suitable for non-persistent data; watch memory limits |
| **External volume** | Provisioned by platform or another service | Not owned by Compose for cleanup | Leave untouched; managed by its dedicated owner |

### 9.2. When CI needs a test database with temporary data

There are two options:

- **Dedicated per-job volume:** use a unique name/label and delete that exact volume only after tests complete and artifacts are saved. Never share a name like `pgdata` across projects.
- **Ephemeral storage:** for data that need not survive container recreation, consider `tmpfs` or re-seeded data, depending on database support and memory limits.

Do not run `docker volume prune -f` to “wipe all test data” on a shared runner. It checks mount attachment state, not business ownership.

### 9.3. Example of creating a named volume with ownership

On a **lab Engine**, using a unique, validated `RUN_ID` issued by CI as in Section 8:

```bash
VOLUME="ci_${RUN_ID}_scratch"

# If it already exists, stop and investigate. Do not claim ownership blindly.
if docker volume inspect "$VOLUME" >/dev/null 2>&1; then
  echo "Volume name collision: $VOLUME" >&2
  exit 4
fi

docker volume create \
  --label "com.example.ci.run-id=$RUN_ID" \
  "$VOLUME"
```

This snippet only creates a labeled temporary volume; do not mount it into production services. It does not fully eliminate concurrent creation races: uniqueness of the project/run ID must be **guaranteed by the orchestrator**. Do not treat labels as cryptographic proof.

### 9.4. When deleting a volume, check ownership and active consumers

Only after jobs/tests have finished, containers mounting the volume have stopped/been removed, and required data has been collected:

```bash
if docker volume inspect "$VOLUME" >/dev/null 2>&1; then
  OWNER=$(docker volume inspect "$VOLUME" \
    --format '{{index .Labels "com.example.ci.run-id"}}')
  if [ "$OWNER" = "$RUN_ID" ]; then
    # docker volume rm refuses if the volume is still in use.
    docker volume rm "$VOLUME"
  else
    echo "Volume owner mismatch: refuse deletion" >&2
    exit 5
  fi
fi
```

Do not pass `-f` to force deletion while a container uses the volume. If Docker reports `volume is in use`, inspect which container mounts it and avoid stopping/removing another job's resources. Matching name and label alone is not enough if the volume **was handed over to a consumer with a separate lifecycle**.

### 9.5. Bind mounts are not deleted automatically by Docker

Example test service with a mount:

```yaml
services:
  app:
    image: busybox:1.36
    volumes:
      - type: bind
        source: ./test-output
        target: /results
```

`docker compose down` deletes project containers and networks, not `./test-output` on the host. In CI, it is better to create scratch directories inside an isolated workspace and let the **runner workspace lifecycle** clean them up after artifact upload.

If a script deletes host files itself, delete only **the exact scratch path created by that job**; never run `rm -rf "$WORKSPACE"` when `WORKSPACE` might be empty, a symlink, outside the allowed root, or a shared directory. Use `mktemp -d` under an authorized directory, record the absolute path, and verify existence, ownership, and protection against symlink replacement before removing.

### 9.6. `down -v` is not the default cleanup

Example CI service with:

```yaml
volumes:
  testdb:

services:
  db:
    image: postgres:17-alpine
    volumes:
      - testdb:/var/lib/postgresql/data
```

With a unique project name, the volume name typically receives the project prefix, yet it still holds data. Only when the test environment **has an explicit disposable-data contract** and no artifacts need retention should you consider:

```bash
# ONLY IN A CI LAB with a unique project and disposable data.
docker compose -p "$PROJECT" -f compose.ci.yaml down -v
```

In this guide, that command is a **conditional example**, not the default step for the Section 6 lab. For external volumes, never delete anything merely because the same project uses it; the external resource owner must manage it separately.

## 10. Image tags, layers, BuildKit cache, and Buildx builders

This category is the easiest way to degrade performance for other jobs if wiped by a blanket “clean Docker” step.

### 10.1. A job-specific image tag differs from shared image layers

A job may build:

```bash
# Template: RUN_ID provided by CI, image repo name controlled.
docker build -t "ci-local-api:$RUN_ID" .
```

The tag `ci-local-api:$RUN_ID` may be a job-specific alias, while the underlying **layers** can be cached and shared across other images. During cleanup, never run `docker image prune -a` merely to remove that tag.

If an organization's policy calls for removing local job image tags, first verify the exact tag/ID, confirm no containers remain referencing it, and ensure no other consumer relies on it; then you can **untag the exact reference**:

```bash
# ONLY when the exact tag belongs to the job; never use wildcards.
# docker image rm "ci-local-api:$RUN_ID"
```

The command is commented out because the image may still be needed by a later test step or incident analysis; **when ownership is uncertain, keep the cache and let runner GC handle it**. Never pass `docker image rm -f` to force removal of shared layers.

### 10.2. `docker image ls` does not show ownership

```bash
docker image ls
docker system df
```

These commands inspect disk usage and image names, not which image is an artifact of a single job. A Docker image can hold multiple tags; removing one tag does not necessarily remove layers. That is normal behavior of a content-addressed image store.

For images pushed to a registry, their lifecycle may belong to **release retention**. Do not delete remote images/tags/digests after a job finishes without approval from the release owner.

### 10.3. Shared BuildKit cache is a platform resource

BuildKit cache reduces build times, especially in CI. Running `docker builder prune` or `docker buildx prune` can reclaim cache that remains valuable to other jobs sharing the same builder or Engine.

A pipeline should:

- Use namespaced caches and explicit policies, such as separate cache refs per repository/branch where appropriate.
- Distinguish cache exported to a registry/remote storage from local builder cache.
- Never invoke cache pruning against a **shared builder** in `after_script`.
- Let platform administrators configure disk quotas, GC, and retention on shared runners.

**Cache is not release data**, nor is it something an arbitrary job may wipe at will.

### 10.4. When each job has a dedicated Buildx builder

Illustrative template, for use only on runners permitted to create `docker-container` builders with an allocated unique name:

```bash
# BUILD_RUN_ID: unique, validated identifier; must not collide with existing builders.
BUILDER="ci_${BUILD_RUN_ID}_builder"

docker buildx create --name "$BUILDER" --driver docker-container

# Build explicitly with the job-owned builder rather than relying on the default.
docker buildx build --builder "$BUILDER" \
  --platform linux/amd64 \
  --tag "ci-build-$BUILD_RUN_ID:local" \
  --load \
  .

# AFTER required outputs are saved, remove only the builder created by this job.
docker buildx rm "$BUILDER"
```

This is a **template** and should not be run without a Dockerfile, CI-provided ID, Buildx, and permission to create builders. `--load` in this example supports only **a single platform** and does not represent pushing a multi-platform index to a registry. A `docker-container` builder spins up a dedicated BuildKit container and state. Cleanup may discard that builder's state/cache depending on driver behavior and flags, so remove it only once you confirm **no other job or runner uses that builder**.

Never run `docker buildx rm` on the default builder or a shared builder merely because its name appears in `docker buildx ls`.

### 10.5. Preflight builder ownership

```bash
docker buildx ls
docker buildx inspect "$BUILDER"
```

These commands **inspect** the identified builder; they do not prove job ownership. Builder creation and removal should be tracked by CI via a resource manifest using an ID allocated solely to that job; if the name already exists, **fail before creating rather than “removing to reclaim the name”**.

### 10.6. When runners are ephemeral

A runner/VM/Engine provisioned fresh for each job and completely destroyed after artifacts are saved simplifies cleanup. Cross-job interference drops sharply because no other job shares the daemon; still, you must:

- Ensure the VM/runner genuinely **belongs to a single job**.
- Avoid leaving credentials, volumes, or host mounts outside the VM uncleaned.
- Upload logs and test results before destroying the VM.
- Enforce TTL/kill/reaper controls for orphaned VMs.
- Manage remote caches and registry artifacts separately.

**An ephemeral runner is an isolation architecture**, not a license for jobs to run `docker system prune -a --volumes` in arbitrary contexts.

## 11. Race conditions, concurrency, and retries: root causes of accidental deletion

CI is not a single isolated script. Multiple pipelines execute on a Docker host simultaneously, and schedulers may restart or retry jobs after timeouts. Safe cleanup must withstand that concurrency.

### 11.1. Why naming the project after the branch is not enough

Consider two concurrent jobs for `feature/payment`:

```text
Job 101 → project feature_payment
Job 102 → project feature_payment
```

Job 101 finishes and runs `docker compose -p feature_payment down` while Job 102 is still running tests. **An identical project name merges two jobs into the same Compose resource group**, breaking the ownership assumption.

Rule: bind the project name to **each individual job attempt**, not solely the repository, branch, commit SHA, or PR number. A single commit can be built multiple times in parallel.

### 11.2. A “non-existent” preflight does not replace unique ID allocation

Two jobs can both observe “project name X does not exist” and then both create X. This is a **time-of-check/time-of-use race** (TOCTOU).

```mermaid
sequenceDiagram
    participant A as Job A
    participant B as Job B
    participant E as Docker Engine
    A->>E: Check if project P exists?
    B->>E: Check if project P exists?
    E-->>A: Not found
    E-->>B: Not found
    A->>E: docker compose -p P up
    B->>E: docker compose -p P up
    A->>E: docker compose -p P down
    Note over B,E: Job B may be impacted
```

Stronger solutions:

- CI orchestration issues a **unique run identity** scoped to the runner/daemon.
- Where an identity could ever be reused, enforce a **platform-managed lock** with TTL and state verification before release.
- Never share the same `-p` across concurrent jobs.
- Where tenant security isolation is required, **separate Docker Engines/runners** instead of relying on Compose project labels.

### 11.3. External networks and volumes can break project isolation

Example:

```yaml
services:
  app:
    image: busybox:1.36
    networks:
      - shared

networks:
  shared:
    external: true
    name: integration-network
```

Even when each job sets its own `-p`, both still attach to `integration-network`. Compose `down` does not delete the external network, which is **correct**: that network lives outside the project lifecycle.

Similarly, an external volume or a bind mount pointing to the same host directory lets jobs interfere with one another. If tests require isolation, use per-job resources or an explicitly designed partitioned/locked data model; never assume `-p` alone suffices.

### 11.4. Host ports are also shared resources

Two projects both declaring:

```yaml
ports:
  - "127.0.0.1:8080:8080"
```

will conflict because both attempt to bind host port 8080 on the same Engine. The fix is not to grant a job broader host-networking privileges.

Preferred options:

1. Run service-to-service tests over the Compose network using service names and **omit host port publishing** when unnecessary.
2. When host access is needed, use a unique host port allocated by CI/the platform or automatic port allocation and read the assigned port via `docker compose port`.
3. If an exact static host port is required, use an isolated runner/Engine or lock the resource at the job scheduler level.

In Section 6’s lab, `ports` is omitted precisely to avoid this issue.

### 11.5. Image tags can also be overwritten concurrently

Running `docker build -t app:ci .` from jobs A and B on the same daemon shares **the same mutable tag**. Job B can reassign the tag before A runs its tests, even though the underlying layers persist.

Solution: tag images per run ID, test the exact image ID/digest produced by that job, and on publish record the registry manifest/index digest rather than relying on shared floating tags inside the pipeline.

## 12. Timed-out jobs, canceled jobs, or runner crashes: why orphans still happen

`trap cleanup EXIT` covers normal exit paths, yet it is **not an infallible reclamation mechanism**:

- `SIGKILL` cannot be caught by the shell.
- The CI provider may abruptly terminate an entire process group or runner VM.
- Power loss, Docker daemon disconnect, or disk exhaustion can occur mid-cleanup.
- A script may be killed before recording resource IDs/labels or uploading its manifest.
- After-job/post-job plugins may not execute under certain failure states.

A second layer is therefore required: an **orphan detector/reaper** managed by the CI platform.

### 12.1. Separate job cleanup from the reaper

```mermaid
flowchart LR
    J["Job-scoped cleanup: trap/finally"] --> S{"Cleanup succeeded?"}
    S -->|"Yes"| O["Record evidence, finish job"]
    S -->|"No / runner died"| M["Resource manifest + labels + runner inventory"]
    M --> R["Platform orphan sweeper"]
    R --> C{"Owner job terminal and TTL expired?"}
    C -->|"No"| W["Keep intact, recheck later"]
    C -->|"Yes"| D["Recheck owner, lease, consumers"]
    D --> E["Remove only verified resources"]
    E --> A["Audit + alert on error"]
```

The reaper must not run under normal CI job credentials. It needs **separate privileges/workflows**, authoritative job status from the CI scheduler, and must never treat a single label as sufficient proof for deletion.

### 12.2. Records needed by the reaper

| Field | Purpose |
|---|---|
| CI provider/instance | Prevents ID collisions across multiple CI installations |
| Project/pipeline/job/attempt ID | Identifies the exact owner |
| Docker context/Engine identity | Identifies which host holds the resources |
| Compose project and resource IDs | Reclaims strictly from the job's created resource list |
| CreatedAt/last heartbeat/lease | Tracks how long the resource may have been orphaned |
| CI job terminal status | Prevents deleting resources of running/queued jobs |
| Cleanup status | Whether cleanup ran and what errors occurred |
| Retention flag/expiry | Preserves data needed for incident investigation |
| Exception/owner/approval | Allows controlled handling of unusual cases |

Never conclude a resource is orphaned solely from `CreatedAt > 30 minutes`: legitimate integration tests can run for hours.

### 12.3. Read-only inventory commands for administrators

```bash
# Inspect containers carrying the organization's dedicated CI labels.
docker ps -a \
  --filter label=com.example.ci.kind=ephemeral-test \
  --format 'ID={{.ID}} NAME={{.Names}} CREATED={{.CreatedAt}}'

# Inspect Compose project labels.
docker ps -a \
  --filter label=com.docker.compose.project \
  --format 'ID={{.ID}} NAME={{.Names}}'

docker network ls --filter label=com.docker.compose.project
docker volume ls --filter label=com.example.ci.run-id
docker buildx ls
```

These commands **delete nothing**. Resources may be created or removed immediately after an inventory snapshot; before deleting, the reaper must re-verify state and coordinate locks/leases as required.

### 12.4. Orphan reclamation should have two phases

**Phase 1 — Flag suspected orphans:**

1. Read inventory from the Engine and resource manifests.
2. Query job state via the **authoritative** CI scheduler.
3. Check TTL/retention flags and whether artifact uploads are still in progress.
4. Classify containers, networks, volumes, builders, and caches.
5. Produce a preview / dry-run list of candidate deletions.

**Phase 2 — Delete after verification:**

1. Acquire necessary locks/leases and re-verify the job remains terminal.
2. Cross-check exact IDs, owner metadata, Docker context, and active consumers.
3. Stop/remove containers under a graceful policy.
4. Remove **job-owned networks and volumes only**, once zero consumers and no retention requirements remain.
5. Remove a dedicated builder if allocated to the job; never prune shared caches/images.
6. Log deleted IDs, timestamps, outcomes, and errors; alert on missing permissions or ownership mismatches.

This is an **operational workflow**, not a one-liner deleting everything matching a label. Upon detecting inconsistencies, the reaper should **fail closed**: skip disputed resources and alert an administrator.

### 12.5. TTL is not permission to delete everything

TTL is one input when assessing orphans, not proof of ownership. A volume holding incident-review data tagged `keep-until=...` may need to outlive the job. Conversely, a running container whose CI scheduler job is already terminal may indicate a hung cleanup process and should be handled per SLA and policy.

## 13. Artifacts and logs must be collected **before** deleting containers

Premature cleanup can destroy the very evidence explaining a failed test. To prevent that:

```text
Test run
   ↓
Capture exit status
   ↓
Collect logs/metrics/results/coverage (sanitized)
   ↓
Upload artifacts to CI storage per retention policy
   ↓
Clean up job-owned containers/networks/volumes
   ↓
Verify cleanup, preserve original exit status
```

### 13.1. Docker logs can be lost when containers are removed

```bash
# Before docker compose down, within the exact project:
docker compose -p "$PROJECT" -f compose.ci.yaml ps -a
docker compose -p "$PROJECT" -f compose.ci.yaml logs \
  --timestamps --no-color --tail=200
```

To store logs as a CI artifact, write them inside the **job's output workspace** and upload via the pipeline. Never push logs containing tokens, passwords, `Authorization` headers, or customer data to public repositories.

Some logging drivers/collectors do not expose identical logs through `docker logs`; empty CLI output does not necessarily mean the application emitted no logs. Check the corresponding collector.

### 13.2. Order matters when named volumes exist

For database/container integration tests:

1. Stop workloads writing new data or take a database-consistent snapshot.
2. Export test results and artifacts to be preserved.
3. Confirm the upload or snapshot succeeded.
4. Stop/remove containers belonging to **that job**.
5. Only then consider deleting the dedicated named volume, if disposable and not under a retention exception.

Never delete volumes before copying artifacts or run `down -v` out of habit when tests fail. A test failure is precisely when logs or fixtures may be needed for investigation.

### 13.3. What if artifact upload fails?

Define an explicit policy:

- For non-sensitive, reproducible test data: perform bounded upload retries, then clean up and log a warning.
- For data critical to a severe incident: transition to **TTL- and approval-gated retention**.
- For sensitive data: never leave it indefinitely on a shared runner; move it to secure, access-controlled storage.

Do not default to “never clean up if upload fails” on disk-constrained hosts. Likewise, do not default to “clean up first, save logs later” when logs exist only inside the container.

### 13.4. Do not let output artifacts become another job’s build inputs

When CI shares workspaces or BuildKit contexts:

- Prevent logs/coverage files containing tokens from being pulled into an image by `COPY . .`.
- Use `.dockerignore` and isolated output directories.
- Do not reuse scratch directories across jobs without isolation.
- Clean up temporary files only within the exact root created by the job; never delete a shared parent directory.

Post-job resource cleanup matters, yet **isolating inputs at build time** is equally vital to avoid leaks and artifact cross-contamination across jobs.

## 14. Integrating cleanup into different CI job patterns

### 14.1. One-shot test container

If you only need to run a test command once and do not need a long-lived container for debugging, Docker supports:

```bash
# Use only in environments authorized to pull this image.
docker run --rm --network none busybox:1.36 \
  sh -c 'echo ci-smoke; test -x /bin/sh'
```

`--rm` instructs Docker to remove the container automatically upon exit under runtime semantics. It reduces manual cleanup, yet **does not guarantee reclamation of everything a job creates**, such as custom networks, named volumes, images, builders, or host files.

If the container stops abruptly due to daemon/host failure, inspect its actual state. If post-exit logs or coverage are needed from inside the container, **export them before automatic removal**; `--rm` is unsuitable when containers must be kept for subsequent evidence collection.

### 14.2. One-shot service in Compose

For integration tests with dependent services (e.g., database + test runner), Compose supports running in the foreground and stopping once the test container exits:

```bash
# TEMPLATE: requires service "test" to exist in compose.ci.yaml.
docker compose -p "$PROJECT" -f compose.ci.yaml up \
  --abort-on-container-exit \
  --exit-code-from test
```

`--exit-code-from test` propagates the `test` service's exit code to the Compose command according to the installed version's semantics; `--abort-on-container-exit` stops remaining services once any container exits. **It does not remove project containers or networks automatically**; you still must run `down` in `trap/finally` after collecting logs/results.

Do not combine `-d` with this foreground exit-code pattern; detached execution requires separate wait/inspect handling.

### 14.3. Pipeline jobs running on Kubernetes or cloud runners

When CI runs inside TTL-bound pods or VMs, Docker cleanup is only part of the picture:

- K8s Job/pod TTLs and namespace isolation do not delete registry tags or object-storage artifacts.
- A Docker-in-Docker sidecar holds its own images/cache/state tied to the pod lifecycle per configuration.
- A remote Docker daemon **outside** the pod can retain containers/networks after the pod disappears.
- Cache exported to a registry/cloud storage follows that store's retention policy.

Know where the actual Docker Engine lives. “The runner pod is gone” does not prove all resources it created on a remote Engine were cleaned up.

### 14.4. CI provider `after_script`, `post`, and `finally`

Each CI platform uses different cleanup syntax. Some hooks execute in **a separate shell or container**, meaning dynamically set variables from the main script do not automatically persist.

Persist non-sensitive identifiers such as `project ID`, created resource IDs, and Docker context into **securely managed job metadata/manifests** so the cleanup phase locates the right resources. Avoid relying on unpersisted shell variables.

Never assume after-job hooks run under every form of cancellation or node loss. Scheduler synchronization and an orphan reaper remain essential for abnormal failures.

### 14.5. Use dedicated runners for untrusted jobs

Pull requests from forks or untrusted contributors can alter Dockerfiles or test scripts. If they can call a shared host's rootful Docker socket, an actor can read or delete other jobs' containers and mounts regardless of labels or project names.

Therefore, rather than relying solely on cleanup scripts, use sandboxed/isolated runners, short-lived credentials, network egress policies, and least-privilege registry permissions. With rootful Docker, access to the socket or `docker` group is **potentially equivalent to host root privilege**; never treat it as an unprivileged test capability.

## 15. Security boundaries of a shared Docker daemon

### 15.1. Project isolation is naming organization, not security isolation

Compose project prefixes, Docker labels, and container names serve to **organize resources**. They do not stop a user with Docker API access from running:

```text
docker rm -f <container-of-other-project>
docker volume rm <other-volume>
docker network rm <other-network>
```

These lines merely **illustrate dangerous permissions**, not commands to execute. When tenants share a daemon, anyone holding Docker API access can typically cross Compose-created namespaces. Do not hand a rootful Docker socket to untrusted jobs and expect labels to protect other jobs.

### 15.2. Defense-in-depth priority order

| Control | What does it mitigate? | Limitations |
|---|---|---|
| Ephemeral Engine/VM per job | Eliminates cross-job interference | Requires managing cost, external cache, and external artifacts |
| Separate runners by trust level | Reduces risk of untrusted code reaching production CI resources | Still requires isolating credentials and networks |
| Unique Compose project ID | Prevents accidental deletion via name collisions | Not an ACL or security boundary |
| Resource labels and ID manifests | Enables tracing and ownership checks | Can be spoofed by any actor with Docker API access |
| Minimal container privileges | Reduces container impact on the host | Docker socket or `--privileged` breaks the model |
| Scoped registry/CI credentials | Limits blast radius if a token leaks | Does not protect a compromised Docker Engine |
| Cleanup trap + orphan reaper | Reduces resource leaks | Needs leases, retention, and failure handling |
| Host-level GC with quotas and review | Keeps shared-runner disk stable | Does not replace job-specific cleanup |

### 15.3. Security anti-patterns to avoid

- Mounting `/var/run/docker.sock` into untrusted containers to perform cleanup without safeguards.
- Adding `--privileged` to test containers just to make the Docker CLI “work”.
- Granting registry-admin tokens to jobs that only need to pull/test images.
- Setting `DOCKER_HOST` to a production daemon in default CI configuration.
- Mounting `/var/lib/docker` or the host root filesystem into test containers.
- Scheduling `docker system prune --force` while active jobs are running without GC coordination.
- Storing unfiltered `docker inspect` / `docker compose config` output in public artifacts when it contains secrets.

**Cleanup must reduce risk, never justify expanding privileges.**

## 16. Observability, metrics, and alerting for cleanup

Cleanup can “succeed” at the command level while still leaving untracked resources behind. A shared runner should track:

| Metric / evidence | Purpose | Owner |
|---|---|---|
| Lingering containers by project/run ID | Detect jobs that failed to clean up | Runner platform |
| CI-labeled networks persisting past TTL | Detect orphaned networks | Runner platform |
| CI-created named volumes without an active owner | Control disk usage and data retention | Runner/platform + data owner |
| Docker Root Dir disk/inode usage | Prevent disk exhaustion | Platform |
| BuildKit cache usage and GC events | Balance build speed and capacity | Platform |
| Cleanup duration and exit code | Detect timeouts and failing commands | CI job |
| Terminal CI jobs with live resources | Trigger orphan analysis | Scheduler/reaper |
| Registry artifact retention and storage | Preserve deploy/rollback capability | Release/registry owner |
| Incident holds / retention exceptions | Prevent deleting needed evidence | Incident owner |

### 16.1. Non-destructive observation commands

```bash
docker system df
docker ps -a
docker network ls
docker volume ls
docker image ls
docker buildx ls
```

When archiving command outputs, record timestamps, context, and Engine identity to distinguish runs and avoid misinterpreting data from a remote daemon.

### 16.2. Do not use host disk usage as proof of job ownership

`docker system df` shows which objects consume space, **not which job is allowed to delete them**. If disk pressure comes from shared cache, apply policy-driven GC/quotas. If it comes from job orphans, verify ownership via the scheduler and resource manifest before deleting.

### 16.3. Alert before disk fills up

Useful warning indicators include:

- Free disk space or available inodes falling below warning thresholds.
- Steadily growing orphan resource counts.
- Unusual spikes in cleanup failure rate or median cleanup duration.
- Builder containers from terminal jobs surviving past TTL.
- A CI project repeatedly leaving named volumes behind after jobs complete.

Exact thresholds depend on disk size, job frequency, retention policies, and workload profile; do not apply one universal number across all organizations.

## 17. Troubleshooting when cleanup behaves unexpectedly

| Symptom | Primary hypothesis | Verification / fix direction |
|---|---|---|
| Job A cleanup makes Job B’s container vanish | Duplicate Compose project name or overly broad name/label deletion | Check `-p`, labels, and job IDs; switch to unique allocation |
| `docker compose down` reports nothing yet containers remain | Wrong project, wrong Docker context, wrong Compose file, or orphan service | Cross-check `com.docker.compose.project`, context, and actual config |
| Named volume remains after `down` | Compose keeps named volumes by default | Assess data/ownership and clean up explicitly if authorized |
| External network is not deleted | Resource does not belong to the project | Expected behavior; leave management to the network owner |
| Job failed and containers remain | Trap registered after `up`, runner `SIGKILL`/node crash, or cleanup error | Inspect job logs; register trap earlier and configure reaper |
| Test failed yet CI shows green | Cleanup command exited 0 and overwrote test exit code | Capture original `$?` and preserve status in `finally` |
| Tests pass and CI stays green even though `down` failed | Cleanup error ignored | Exit non-zero or alert/handoff per policy |
| Duplicate container name `test-db` | Static `container_name` with concurrent jobs on shared Engine | Remove `container_name` or use unique per-job IDs |
| Docker host port 8080 already allocated | Two projects publishing the same host port | Use service-to-service networks, auto ports, or isolated runners |
| Image tag `latest` points to another job's build | Two jobs sharing a mutable tag | Use run-scoped tags/digests and explicit publish policy |
| `docker image rm` does not free disk | Shared layers or retained cache | Inspect `docker system df`; leave GC to platform admins |
| `docker image rm` refuses | Other images/containers reference it | Avoid forcing `-f`; inspect consumers |
| `docker volume rm` reports in use | A container still mounts it, possibly from another job | Inspect mounts; stop only the authorized owner |
| Build cache fills disk | Shared builder cache lacks GC policy | Admins set GC/quotas instead of per-job pruning |
| `docker buildx rm` removes wrong builder | Using default/shared builder name | Create dedicated builders and track ownership manifest |
| Canceled CI job skips after-script | Runner hard timeout/kill signal | Platform orphan reaper driven by scheduler state and TTL |
| Reaper deletes a running job's resources | Relied on resource age without checking lease/job state | Recheck status, locks, active heartbeats, and ownership |
| Logs vanish right when a test fails | Containers removed before collecting artifacts | Collect logs/reports before `down` and upload safely |
| Secrets appear in CI cleanup artifacts | Raw `inspect`/config/logs archived | Select fields, redact, and rotate exposed tokens |
| Docker context shifts mid-job | Untrusted job altered `DOCKER_HOST` or context | Pin endpoints, isolate cleanup identity, verify Engine |
| Distinct project names still collide on data | Shared bind mount, external volume, or external network | Audit external resource lifecycle and isolation |
| Fresh runner still sees prior orphans | Engine/shared data-root is not ephemeral | Inspect runner architecture, reaper/TTL, and leak history |
| Repeated cleanup reports resource not found | Already cleaned earlier or race condition | Make cleanup idempotent with checks; never compensate with wildcards |
| `no space left on device` after many builds | Unbounded images/cache/volumes lacking GC/retention | Classify resources, apply platform GC, avoid per-job pruning |

### 17.1. `down` fails partway through

If `docker compose down` fails because a network still has active endpoints or the daemon API transiently fails:

1. Record the exit status, error logs, and context.
2. Inspect remaining project containers/networks/volumes with **read-only** commands.
3. Identify which endpoint still holds the network; never force-disconnect containers belonging to another project.
4. If the resource genuinely belongs to this job, retry bounded cleanup per runbook.
5. If ownership or cross-job dependencies are unclear, stop and escalate to the runner administrator.

Never work around a single project cleanup failure by running `docker network prune` or restarting the Docker daemon wholesale.

### 17.2. When a cleanup hook runs twice

A CI framework or reaper may invoke cleanup after an initial attempt. Cleanup should be **idempotent** within safe bounds: an already-removed project is an acceptable outcome, provided an old ID is never applied to newly created resources. “Not found” can be benign, whereas an **ownership mismatch** must never be silently ignored.

### 17.3. When a volume is retained for investigation

Document the owner, reason, TTL, secret storage location, approver, and deletion criteria. Never attach that volume to another job to “reuse cache” without explicit policy approval; its contents may hold secrets or unclean test state.

## 18. Standard runbook: creating, using, cleaning up, and verifying CI resources

In a real CI platform, follow one consistent runbook instead of letting every team invent ad-hoc deletion commands with unclear scope.

### 18.1. Pre-creation phase

| Check | Why is it needed? | Expected outcome |
|---|---|---|
| Docker Engine/runner assigned to job | Prevents running against production context | Engine identity matches scheduler allocation |
| Source/job trust level | Prevents untrusted PRs from touching privileged sockets | Appropriately isolated runner |
| Unique project/run ID | Prevents concurrent job/retry collisions | Namespaced, unique Run ID |
| Planned resource types | Tracks expected containers, networks, volumes, builders | Resource manifest/estimate |
| Any external dependencies? | Avoids deleting shared volumes/networks/registry tags | Explicit list of preserved external resources |
| Required artifacts? | Prevents deleting logs/data prematurely | Artifact collection plan |
| Cleanup failure policy | Separates test failure from cleanup failure | Exit semantics, alerts, and reaper owner |

On shared hosts, enforce a single policy for the Docker API endpoint, project naming, and permissions so jobs cannot claim shared resources arbitrarily.

### 18.2. Resource creation phase

1. Use a unique `PROJECT`/`RUN_ID`, never just branch or repository name.
2. Pass a fixed Compose `-p` or capture container IDs from `docker run`.
3. Apply consistent labels to traceable resources.
4. Avoid static `container_name` and static host ports.
5. Do not mount external volumes/data unless required by tests.
6. Never use `--privileged` or mount the Docker socket for untrusted code.
7. Register cleanup `trap/finally` before any operation that may create partial resources.

### 18.3. Testing phase

- Run smoke, integration, or security tests within the job's project.
- Record the test exit code so cleanup cannot mask the outcome.
- Collect authorized logs, coverage, result files, container IDs, and metrics.
- When a test fails, **do not discard logs before saving them**, yet do not keep containers indefinitely.
- Tag preserved artifacts according to retention policy.

### 18.4. Cleanup phase

Typical sequence:

```text
1. Stop generating new resources and collect artifacts
2. Stop/remove the job's exact containers (gracefully when appropriate)
3. Remove the exact networks created by the project/job
4. Evaluate/remove job-scoped volumes no longer under retention
5. Remove dedicated Buildx builder if provisioned for this job
6. Do not prune shared images, caches, or volumes
7. Verify remaining resources and record the outcome
```

With Compose, steps 2–3 usually combine into `docker compose -p "$PROJECT" -f ... down`. Volume and builder steps require separate checks. If cleanup errors occur, **do not substitute broader commands**; troubleshoot based on the exact error and ownership.

### 18.5. Post-cleanup verification phase

Example read-only commands against the target Engine:

```bash
docker ps -a --filter "label=com.docker.compose.project=$PROJECT"
docker network ls --filter "label=com.docker.compose.project=$PROJECT"

# Job-owned volumes and builders checked against the job manifest:
docker volume ls --filter "label=com.example.ci.run-id=$RUN_ID"
docker buildx ls
```

**PASS does not mean “zero images left on the host”**. It means:

- Job-owned containers and networks **have been cleaned up**.
- Dedicated volumes/builders are cleaned up or carry an explicit retention exception.
- Other jobs' resources remain intact in their expected state.
- CI test status is preserved accurately and cleanup status is recorded.
- Shared image layers, caches, and external resources were not deleted by job cleanup.

### 18.6. Handoff metadata from job to runner platform

An audit metadata sample containing no tokens:

```json
{
  "ci_instance": "ci.example.invalid",
  "project_id": "42",
  "pipeline_id": "1087",
  "job_id": "90021",
  "attempt": "1",
  "docker_engine": "runner-lab-01",
  "compose_project": "ci_42_1087_90021_1",
  "resource_types": ["containers", "networks"],
  "artifact_upload": "complete",
  "cleanup": "completed",
  "retained_resources": []
}
```

This is a **format example**. In production systems, field names must match internal schemas; never treat job-written strings as authoritative when the runner/scheduler holds more trustworthy state. When `cleanup=failed`, record exact IDs and errors for the reaper.

## 19. When cleanup accidentally affects another job

Prevention alone is not enough; a runbook must also define incident response.

### 19.1. Warning signs

- Job B loses its container right as Job A runs `down`.
- A network shared by multiple project endpoints suddenly disappears.
- A deleted named volume causes a test database or application to lose data.
- A shared BuildKit builder is removed, failing builds across jobs.
- Widespread cache pruning causes build times to spike alongside disk and network load.
- Cleanup logs show `prune -a` or wildcards without an owner filter.

### 19.2. Initial response

1. **Halt any broader cleanup** and preserve logs/evidence.
2. Identify the exact Docker Engine/context and the job that issued the command.
3. Record timestamps, resource IDs, project labels, job names, and the executed command sequence.
4. Notify affected job/service owners and assess data loss or security impact.
5. Do not silently recreate empty volumes/databases just to “make CI green” if data recovery is needed.
6. Restore services, caches, or data according to an owner-approved recovery plan.
7. Update isolation, unique naming, locking/leases, and cleanup gates to prevent recurrence.

If production is impacted or secrets are exposed, escalate as a coordinated security, data, and infrastructure incident rather than patching a script and closing the ticket.

### 19.3. Lessons on controlling blast radius

A well-designed cleanup workflow satisfies two properties:

- **Even if cleanup runs at the wrong time**, it targets only the job's own resources and aborts on unclear ownership.
- **Even if cleanup fails to run**, a platform orphan reaper with TTL reclaims resources after verifying the job finished—without pruning everything.

No single Docker CLI flag guarantees both properties. They emerge from identity, isolation, lifecycle management, and auditing.

## 20. Checklist before deploying CI cleanup to production runners

### 20.1. Permissions and partitioning

1. Does the job's Docker Engine/context point to an authorized host/runner?
2. Is untrusted PR code isolated from rootful Docker sockets and production secrets?
3. Does every job attempt receive a unique ID across the shared daemon scope?
4. Does the CI platform manage collisions/locks rather than trusting a preflight check alone?
5. Is the Compose project name passed consistently via `-p` in every command?
6. Are static `container_name` and static host ports avoided across parallel jobs?
7. Do external networks, volumes, and registry artifacts have separate owners and retention rules?
8. Are registry build/pull/push permissions scoped to least privilege?

### 20.2. Cleanup and data

9. Is the cleanup `trap/finally` registered **before** any resource-creating command?
10. Is the original test exit code preserved after cleanup?
11. If cleanup fails while tests pass, does the job report status according to policy?
12. Are `docker system prune`, `volume prune`, and `builder prune` absent from job-scoped cleanup?
13. Does `docker compose down` target the exact project/file and avoid `-v` without a disposable-data contract?
14. For `docker run`, are container IDs saved and owner labels verified prior to deletion?
15. For named volumes, are data retention and active consumers checked before deletion?
16. Are host bind-mount directories distinguished from Docker-managed volumes?
17. Are shared image caches and shared builders left to platform GC?
18. When a job uses a dedicated Buildx builder, is ownership recorded and only that dedicated builder removed?
19. Are logs, test results, and coverage collected before removing containers/volumes?
20. Do artifact uploads enforce appropriate redaction, retention, and access controls?

### 20.3. Recovery and post-checks

21. Does a platform-managed orphan reaper cover jobs killed by `SIGKILL`, timeout, or node crash?
22. Does the orphan reaper verify authoritative job status, TTL, locks, and resource ownership?
23. Do incident retention exceptions specify an owner and expiry rather than lasting indefinitely?
24. Is cleanup idempotent within safe bounds and fail-closed on ownership mismatch?
25. Has the lab scenario confirmed project A can be cleaned while project B keeps running?
26. Are Docker Engine identity, project ID, created/deleted resource IDs, and timestamps logged?
27. Are alerts configured for disk/inodes, orphan counts, cleanup failures, and shared cache pressure?
28. Is there a procedure to halt broad cleanup if cross-job impact is detected?
29. Has it been verified that release artifacts and registry tags **are not deleted** on job lifecycle?
30. Have runbooks and scripts been code-reviewed and tested on an isolated runner before broad rollout?

If a high-risk criterion is unmet, prioritize **runner isolation and privilege separation** over compensating with wildcard scripts and hoping they do not pick the wrong target.

## 21. Self-check questions

1. Why is `docker system prune -a --volumes` unsuitable as default cleanup for a shared CI job?
2. How does “unused” differ from “job-owned”?
3. Distinguish ephemeral per-job resources, shared caches, and external/persistent resources.
4. Why is `docker context show` an important preflight step?
5. Which components should a CI job identity include to avoid retry collisions?
6. Why is naming a project after a branch or commit SHA insufficient?
7. Does a “project does not exist” preflight check prevent TOCTOU races?
8. How does `docker compose -p P down` differ in scope from `docker system prune`?
9. Does `docker compose down` remove named volumes and images by default?
10. When can `docker compose down -v` be justified, and when is it dangerous?
11. Why is `container_name: test-db` an anti-pattern on runners executing parallel jobs?
12. Does Compose project isolation fully protect an external network?
13. What happens when two differently named projects both publish host port 8080?
14. Why do labels help traceability without acting as a security boundary?
15. Why should a rootful Docker socket be treated as potentially equivalent to host root privilege?
16. With `docker run`, why is saving the container ID stronger than deleting by substring `test` in the name?
17. Why verify the owner label right before removing a container or volume?
18. What does `docker run --rm` clean up automatically, and what does it leave behind?
19. Does `docker compose up --exit-code-from test` remove the entire project automatically?
20. Why register `trap cleanup EXIT` before `up -d`?
21. In Bash, why must `$?` be saved before executing any cleanup command?
22. If tests return 17 and cleanup returns 0, what should the final exit code be?
23. If tests return 0 but cleanup fails, how should CI reflect the outcome?
24. Why do `SIGKILL` and node crashes create potential orphan containers?
25. What information does an orphan reaper need besides resource age?
26. Why shouldn't everything labeled `ci` be deleted once past a TTL?
27. Why does `docker volume prune` not automatically know which volumes must be kept for investigation?
28. Why might `docker image rm` on one tag not reduce disk usage?
29. Should shared BuildKit cache be managed by job cleanup or runner platform GC?
30. When is it safe to remove a dedicated Buildx builder?
31. Why must logs and test artifacts be collected before removing containers?
32. If artifact upload fails, what factors determine whether to clean up or retain?
33. Does running CI jobs inside ephemeral pods guarantee a remote Docker Engine is also cleaned up?
34. When two jobs share a host bind-mount directory, are distinct project names enough to isolate their data?
35. What conditions must hold to declare cleanup successful without impacting other jobs?

### Reference hints

- **Questions 1–4:** Cleanup must follow ownership and lifecycle, not “unused”. Verify the Docker context points to the job's Engine.
- **Questions 5–7:** Unique Run ID per job attempt and CI namespace; branch/commit are insufficient; preflight without locking suffers from race conditions.
- **Questions 8–13:** Compose `-p` bounds project scope; `down` preserves images/named volumes by default. Use `down -v` only for disposable data. External resources and host ports can still be shared.
- **Questions 14–18:** Labels/IDs aid auditing but do not replace Engine isolation. `--rm` mainly removes the container on exit, not all Docker/host resources.
- **Questions 19–23:** Foreground test/Compose exit semantics still need `down` afterward; trap early and preserve the original exit status.
- **Questions 24–27:** Runner crashes need a reaper with scheduler status, TTL, leases/locks, and resource manifests. Never run `volume prune` based on guessed ownership.
- **Questions 28–30:** Images/layers/caches may be shared; remove dedicated builders only after confirming owner and zero consumers.
- **Questions 31–35:** Collect artifacts before `down`, apply explicit retention policy on upload failures, account for remote/external state, and verify other jobs remain unaffected.

## 22. Conclusion

**Safe CI resource cleanup does not mean deleting as much as possible.** It means each job creates resources within a **uniquely identified scope**, records ownership, cleans up its temporary project/containers/networks/volumes at end-of-lifecycle, preserves test outcomes, and leaves shared image caches, builders, external resources, and other jobs' data untouched.

For Compose, `docker compose -p <PROJECT> -f <FILE> down` is effective when the project name is genuinely unique; `down -v` requires explicit data evaluation, while `docker system prune` and Engine-wide prunes are **not per-job defaults**. For `docker run`, record IDs and verify ownership before deleting. For abruptly terminated jobs, rely on a platform-managed orphan reaper rather than `trap` alone.

By combining **CI identity, runner isolation, cleanup with clear exit semantics, artifact retention, a TTL/lock-backed reaper, and post-cleanup verification**, CI/CD systems can run concurrently, use resources efficiently, and clean up after every job without disrupting or losing data belonging to other work.
