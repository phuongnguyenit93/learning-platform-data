# Using a Unique Project Name per CI Run in Docker Compose

Docker Compose is very useful for standing up integration test environments: creating API, database, cache, queue, network, and volume resources; waiting for dependencies to pass healthchecks; running a test runner; and cleaning up resources after testing. However, if **two CI runs share a Docker Engine and use the same project name**, Compose can treat them as **the same project**. A later job can recreate the earlier job's containers, share named volumes, skew test results, or delete an environment another job is still using.

The foundational solution is to **assign a unique, stable project name for the entire lifecycle of each CI job/resource group**, and pass **that exact name** to every `config`, `up`, `run`, `ps`, `logs`, and `down` command. Using a unique name lets Compose name and label the resources it manages per project. Even so, a unique name **does not isolate everything on the Docker host**: fixed host ports, bind mounts, volumes/networks declared `external` or with a fixed `name`, shared image tags, and Docker daemon privileges can still collide.

This lesson belongs to the **Testing and CI** chapter of the **DEVOPS_DOCKER_COMPOSE** module. We will examine how Compose derives project names, precedence rules, how to construct safe project IDs for parallel pipelines, and then practice running two independent projects from one `compose.yaml` with Redis and a Python test runner. Finally, the lesson provides GitHub Actions and GitLab CI examples plus cleanup that preserves the test exit code.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain what **project name** does in Compose's service, network, and volume model.
2. Distinguish `-p`, `COMPOSE_PROJECT_NAME`, top-level `name:`, and names inferred from directory names.
3. Generate **valid, unique project names per CI execution unit** from stable CI-provided IDs rather than raw arbitrary branch names.
4. Keep the same project name consistent across **startup → test → result collection → cleanup**.
5. Understand Compose's isolation scope and the cases that still collide: host ports, bind paths, external resources, `container_name`, and image tags.
6. Design a one-off test runner using `docker compose run --rm`, healthcheck-gated dependencies, and isolated named volumes.
7. Verify two coexisting projects have separate data even when declaring the same logical volume name in YAML.
8. Clean up CI with `down -v --remove-orphans` **only on verified disposable projects**, without deleting other environments' data.
9. Preserve test exit codes when cleanup fails, preventing false-PASS pipelines.
10. Handle retries, parallel matrix runs, shared runners, and leftover resources after job cancellation.

**Prerequisites:** Docker Engine/Docker Desktop, Docker Compose plugin v2, and daemon access. The lab uses `redis:7-alpine` and `python:3.12-alpine`; no Dockerfile or external Python libraries are needed. All keys/data are **dummy** data solely for learning. Do not apply the lab's volume deletion commands to important data.

## 2. Project Name Is the Identifying Unit of a Compose Application

Compose has the concept of a **project**: the set of services, containers, networks, volumes, and resources managed by one Compose model. When two different project names are used, Compose generally names the resources **it creates and manages** based on the corresponding project name.

For example, with the same file:

```bash
docker compose -p ci-alpha up -d
docker compose -p ci-beta up -d
```

Logically, there are now **two independent projects**:

```mermaid
flowchart TD
    Y["Same compose.yaml"] --> A["Project ci-alpha"]
    Y --> B["Project ci-beta"]
    A --> AN["Network ci-alpha_default"]
    A --> AV["Volume ci-alpha_test-data"]
    A --> AC["Alpha's cache container"]
    B --> BN["Network ci-beta_default"]
    B --> BV["Volume ci-beta_test-data"]
    B --> BC["Beta's cache container"]
```

Hyphens or underscores in **auto-generated container names** can vary by Compose version/settings. Do not write tests that hardcode generated container names. Look them up using `docker compose -p NAME ps -q SERVICE` or Compose labels instead of guessing names.

### 2.1. Resources Normally Isolated per Project

| Resource | With different project names | Notes |
| --- | --- | --- |
| **Service containers** | Two separate sets of containers | Unless a fixed `container_name` forces a collision |
| **Default network** | Each project gets its own network | Containers only auto-resolve services on networks they join |
| **Compose-managed named volumes** | Usually named with project + logical volume name | Not true if a fixed `name:` or `external: true` is declared |
| **Service DNS** | Names like `cache`/`db` resolve inside their respective network | Not host-wide DNS |
| **Project labels** | Tagged with `com.docker.compose.project` for lookup | Used when verifying ownership or performing controlled cleanup |
| **Lifecycle with `down`** | Targets only the selected project | A wrong name can delete the wrong project or miss cleanup |

**Project isolation is how Compose organizes resources, not a security boundary equivalent to a separate Docker daemon.** Anyone with appropriate Docker daemon control permissions can inspect or manipulate containers/volumes across projects.

### 2.2. Why Identical Project Names Cause CI Failures

Suppose two concurrent jobs run from the same Compose model directory:

```text
Job A: docker compose -p ci-shared up -d
Job B: docker compose -p ci-shared up -d
Job A: docker compose -p ci-shared run --rm check
Job B: docker compose -p ci-shared down -v
```

Both jobs share the **same project** `ci-shared`. When job B runs `down -v`, it can delete the containers, networks, and named volumes job A still needs. If both tests write to the same database/Redis, results become order-dependent.

**This is an identity and resource-ownership bug**, not necessarily a YAML syntax or healthcheck failure. Fix it by assigning a unique project name to **each independent test unit**, not by adding `sleep 10` to reduce collision odds.

## 3. Where Does Compose Get the Project Name?

Docker Compose supports multiple naming sources. Common precedence, from **highest to lowest**:

1. CLI flag **`-p PROJECT`** or `--project-name PROJECT`.
2. Environment variable **`COMPOSE_PROJECT_NAME`**.
3. Top-level **`name:`** attribute in the Compose model (when merging multiple files, precedence rules govern the resolved name).
4. The directory name containing the first specified Compose file or the corresponding project directory.
5. The current working directory name where applicable when no config file is explicitly given.

Example:

```yaml
name: local-default

services:
  cache:
    image: redis:7-alpine
```

If you run:

```bash
docker compose -p ci-123 up -d
```

then **`-p ci-123` overrides `name: local-default`**. This lets you keep a convenient top-level name for local development while CI enforces collision-free project names.

### 3.1. Comparing Naming Methods

| Method | Command/example | When to use |
| --- | --- | --- |
| `-p` | `docker compose -p ci-123 up -d` | Most explicit in scripts/runbooks |
| `COMPOSE_PROJECT_NAME` | `COMPOSE_PROJECT_NAME=ci-123 docker compose up -d` | CI passes the name via env across multiple commands |
| Top-level `name:` | `name: local-default` | Convenient default for single-developer local work |
| Directory name | No name specified | Easy to start, **not reliable enough for parallel CI** |

**Never mix inconsistently** `-p ci-a` for `up` and `COMPOSE_PROJECT_NAME=ci-b` for `down`. The command with `-p` uses the flag's name; if cleanup omits the flag and falls back to another source, `ci-a` resources leak or you accidentally tear down `ci-b`.

### 3.2. Valid Naming Rules

A Compose project name must:

- Start with a **lowercase letter a–z or digit 0–9**.
- Contain only **lowercase letters a–z, digits 0–9, hyphens `-`, and underscores `_`**.

**Valid examples:** `ci-42-103`, `test_9821`, `compose-ci-a7`.

**Examples not to use directly:** `Feature/Login` (uppercase and `/`), `fix bug` (space), `#123` (invalid starting character), `release.v2` (dot). Raw branch names, PR titles, and repository names are not guaranteed to satisfy these rules.

Prefer building names from **reliable numeric CI IDs** with a safe prefix like `ci-`. If an arbitrary ref/branch/shard must be used, normalize to lowercase and replace invalid characters, guarding against empty strings or collisions after normalization. Also bound practical length so downstream resource names do not exceed tool limits.

## 4. Which IDs Give Each CI Run a Unique Name?

"Unique name per run" should match the **unit requiring isolation**:

- An independent pipeline/job needs its own project.
- Two matrix shards running concurrently on the **same Docker Engine** need two different projects.
- A retry may need a fresh environment so it does not reuse failed-run data.
- Multiple steps within **one job** must use the **same project name** to reach the services they started.

### 4.1. Recommended Formula

```text
project_name = "ci-" + repository_or_project_id
                    + "-" + run_or_pipeline_id
                    + "-" + attempt_or_job_id
                    + "-" + shard_id_if_parallel
```

You do not need every component if the platform already supplies a **globally unique job ID** across the Docker host; what matters is guaranteeing **uniqueness across every job that could run concurrently on the same daemon**.

| ID component | Purpose | Mistake to avoid |
| --- | --- | --- |
| Repository/project ID | Separates multiple repositories sharing a runner | Using a raw repository name with invalid characters |
| Pipeline/run ID | Separates different runs | Using a static branch name instead of a run ID |
| Attempt/job ID | Separates retries or distinct jobs | Retries reusing the old name while old volumes/containers remain |
| Matrix/shard ID | Separates parallel test branches | Sharing one name across the whole matrix on the same Engine |

Examples:

```text
ci-24-902101-1-alpha
ci-24-902101-1-beta
ci-24-902101-2-alpha
```

All three strings are valid. Different shards or attempts will not point to the same Compose project, provided every command uses the exact name.

### 4.2. The Name Must Stay Stable Within One Job

**Wrong:**

```bash
docker compose -p ci-job-101 up -d
docker compose -p ci-job-102 run --rm check
docker compose -p ci-job-103 down -v
```

These are **three different projects**, not three steps of one project. The test will not find the started cache/database, and cleanup will not remove the right resources.

**Right:**

```bash
PROJECT=ci-job-101

docker compose -p "$PROJECT" config --quiet
docker compose -p "$PROJECT" up -d --wait cache
docker compose -p "$PROJECT" run --rm check
docker compose -p "$PROJECT" down -v
```

Every command uses **one `PROJECT` value**. `down -v` is appropriate only because this is a **disposable CI project** whose named volumes are meant to be deleted. For dev/production stacks holding data to preserve, use `down` without `-v`.

## 5. Isolation Scope: What Project Names Do NOT Solve

A unique project name is necessary, but **not sufficient** to guarantee two CI jobs cannot interfere on the same Docker Engine.

| Case | Why does it still collide? | How to handle |
| --- | --- | --- |
| `ports: ["8080:80"]` in both jobs | Host port 8080 is a **shared daemon/host resource** | Do not publish if testing internally; or allocate dynamic/per-job ports |
| `container_name: my-api` | Fixed container names are daemon-unique | **Omit `container_name`** when parallel projects are needed |
| `volumes.dbdata.name: shared-db-data` | Fixed volume name bypasses project namespacing | Let Compose name it or use an intentionally dedicated data source |
| `volumes.dbdata.external: true` | Multiple projects reference the **same external volume** | Avoid sharing across independent integration tests |
| `networks.backbone.external: true` | Two projects join the same external network | Control access/permissions and DNS name collisions explicitly |
| Bind mount `/shared/data:/data` | Both projects write to the **same host path** | Give each job its own workspace/path or use project-managed named volumes |
| `image: app:test` built from different code | Image tag lives in the daemon's **shared image store** | Tag per job/digest or avoid sharing mutable tags |
| `network_mode: host` | Drops container network namespace isolation | Avoid in parallel CI labs unless truly required |
| Shared Docker daemon/socket | Daemon admin privileges are not scoped per project | Use isolated runners/daemons or an appropriate trust/privilege model |
| Host CPU/RAM/disk | Physical resources remain shared | Enforce concurrency limits, resource limits, cleanup, and monitoring |

### 5.1. Host Ports Are the First Common Collision

**Pattern prone to conflict:**

```yaml
services:
  api:
    image: nginx:stable-alpine
    ports:
      - "8080:80"
```

Two differently named projects still cannot bind the same **host IP + host port + protocol** on one machine. Changing the project name does not make `8080` a "project-private port."

**Better option for CI integration tests:**

```yaml
services:
  api:
    image: nginx:stable-alpine
    # Do not publish ports when the test runner shares the Docker network.

  check:
    image: alpine:3.20
    # Call http://api:80 via service name and container port.
```

When tests run inside the Compose network, **there is no need to publish the API port to the host**. If CI genuinely requires host access, consider dynamic port publishing queried via `docker compose port`, or allocate dedicated managed port ranges.

### 5.2. Fixed Names or `external` Can Intentionally Share Data

```yaml
# Illustrates risk only; do not use as default for parallel CI.
services:
  db:
    image: postgres:16-alpine
    volumes:
      - data:/var/lib/postgresql/data

volumes:
  data:
    name: shared-data
```

`shared-data` is an explicit fixed name without a project prefix like `ci-a_data`. Two runs using the same file can point to **one shared data source**, breaking test independence.

Declaring `external: true` also indicates a resource whose lifecycle lives **outside the project**; `down -v` does not delete external volumes. Conversely, a **non-external volume forced to the same `name`** can trigger ownership label errors/warnings or still create shared-data risks. Never treat this as isolation design.

### 5.3. Project Name Is Not a Security Boundary

Never run **untrusted** pull requests with access to a runner's Docker socket holding sensitive data/credentials merely because `-p` is unique. Anyone controlling Docker commands against a shared daemon can wield broad host privileges unrestricted by project labels.

Separate workloads with **properly managed runners/daemons/VMs**, restrict credentials, avoid mounting the Docker socket into containers, never expose production secrets to tests, and clean hosts according to policy.

## 6. Lab: Two Redis Projects with Separate Named Volumes and Networks

This hands-on lab uses only **one `compose.yaml` file**, no Dockerfile, and no host ports. We run **the exact same Compose model** twice under project names `ci-a` and `ci-b`. Each project gets its own Redis instance, named volume, and Python test runner.

The test runner writes a **marker** to Redis key `ci:owner`. If the key already belongs to a different marker, it fails to expose unintended state sharing. This mechanism is strictly a **learning check**; it is not a security control or absolute proof of isolation.

### 6.1. Structure

```text
ci-project-lab/
└── compose.yaml
```

Create a separate `ci-project-lab` directory and save `compose.yaml`:

```yaml
name: ci-project-lab

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - test-data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 3s
      timeout: 2s
      retries: 20
      start_period: 3s

  check:
    image: python:3.12-alpine
    profiles: ["test"]
    environment:
      RUN_MARKER: "${RUN_MARKER:-local}"
    depends_on:
      cache:
        condition: service_healthy
    command:
      - python
      - -u
      - -c
      - |
        import os
        import socket

        marker = os.environ["RUN_MARKER"]
        if not marker:
            raise SystemExit("FAIL: RUN_MARKER is empty")

        def redis_command(sock, reader, *args):
            parts = [str(arg).encode("utf-8") for arg in args]
            payload = b"*" + str(len(parts)).encode() + b"\r\n"
            for part in parts:
                payload += (
                    b"$" + str(len(part)).encode()
                    + b"\r\n" + part + b"\r\n"
                )
            sock.sendall(payload)

            kind = reader.read(1)
            line = reader.readline().rstrip(b"\r\n")
            if kind == b"+":
                return line.decode("utf-8")
            if kind == b"$":
                size = int(line)
                if size < 0:
                    return None
                value = reader.read(size)
                if reader.read(2) != b"\r\n":
                    raise RuntimeError("invalid bulk reply")
                return value.decode("utf-8")
            if kind == b":":
                return int(line)
            raise RuntimeError("Redis command failed")

        with socket.create_connection(("cache", 6379), timeout=5) as sock:
            reader = sock.makefile("rb")
            assert redis_command(sock, reader, "PING") == "PONG"

            # SET NX atomically claims initial ownership.
            result = redis_command(
                sock, reader, "SET", "ci:owner", marker, "NX"
            )
            if result is None:
                owner = redis_command(sock, reader, "GET", "ci:owner")
                if owner != marker:
                    raise SystemExit(
                        "FAIL: project state belongs to another run"
                    )
            elif result != "OK":
                raise SystemExit("FAIL: cannot set owner marker")

            assert (
                redis_command(sock, reader, "GET", "ci:owner")
                == marker
            )
            print("PASS: isolated run marker =", marker, flush=True)

volumes:
  test-data:
```

### 6.2. Why Does This Example Work?

- `redis:7-alpine` includes Redis server and `redis-cli` for the healthcheck.
- `python:3.12-alpine` provides the Python standard library, sufficient to connect to Redis over a socket and speak the Redis Serialization Protocol (RESP). No `pip install` needed.
- Redis has named volume `test-data:/data` with append-only enabled so test state persists across recreate/down-up within the same project.
- No `ports:` are declared, so the test runner calls `cache:6379` over the **project's default network**.
- `check` belongs to profile `test`, making it suitable as a one-off test. `docker compose run --rm check` can still target that service directly.
- `depends_on: condition: service_healthy` waits for Redis via `redis-cli ping` during startup.
- Top-level `name: ci-project-lab` is merely a **default**; any command with `-p ci-a` or `-p ci-b` **overrides** that name.

**Security:** Redis in this lab has authentication disabled. It publishes no host ports and is strictly for an isolated test environment. This is **not** how to deploy production Redis on runners processing untrusted code.

### 6.3. Preflight for Both Projects

From `ci-project-lab`:

```bash
docker compose version
docker compose -p ci-a config --quiet
docker compose -p ci-b config --quiet
```

Both `config --quiet` commands should succeed. Although using **one** YAML file, each command pins its own project name. If sharing a Docker Engine with others, rename `ci-a` and `ci-b` with a personal/CI job prefix to avoid colliding with existing projects.

### 6.4. Starting Project A

```bash
docker compose -p ci-a up -d --wait cache
docker compose -p ci-a ps
docker compose -p ci-a run --rm -e RUN_MARKER=A check
```

Expected output from the test runner:

```text
PASS: isolated run marker = A
```

Explanation:

- `up -d --wait cache` starts **only Redis** in project `ci-a` and waits for its healthcheck.
- `run --rm -e RUN_MARKER=A check` creates a one-off container with marker A, executes the probe, and **returns the test exit code**; `--rm` removes the one-off container afterward.
- `-e RUN_MARKER=A` overrides the variable for that test container only, without altering the project name or other projects' data sources.
- No `.env` file is needed because the marker is passed directly to the test container.

### 6.5. Starting Project B with the Same YAML

Without changing the file:

```bash
docker compose -p ci-b up -d --wait cache
docker compose -p ci-b ps
docker compose -p ci-b run --rm -e RUN_MARKER=B check
```

Output:

```text
PASS: isolated run marker = B
```

Because Compose created the two projects under different names, `ci-b`'s `check` container resolves hostname `cache` **inside `ci-b`'s network**, not `ci-a`'s Redis. The exact same service DNS name `cache` works in both projects without hardcoding IPs.

### 6.6. Re-reading Project A to Confirm B Did Not Overwrite Its Data

```bash
docker compose -p ci-a run --rm -e RUN_MARKER=A check
docker compose -p ci-b run --rm -e RUN_MARKER=B check
```

Both continue to PASS while each project retains its own marker. If you intentionally invoke `ci-a` with `RUN_MARKER=B`, the check detects the key is owned by another run:

```bash
# INTENTIONAL NEGATIVE TEST — expects non-zero exit code.
docker compose -p ci-a run --rm -e RUN_MARKER=B check
```

Expected output:

```text
FAIL: project state belongs to another run
```

**Interpret carefully:** this proves a test targeted the **wrong project (`ci-a`)**, not that Docker Compose failed to isolate them. When CI assigns a unique project name properly, each test gets its own volume and network.

### 6.7. Inspecting Which Resources Belong to Each Project

```bash
docker compose -p ci-a ps -a
docker compose -p ci-b ps -a
docker compose ls
docker volume ls --filter label=com.docker.compose.project=ci-a
docker volume ls --filter label=com.docker.compose.project=ci-b
docker network ls --filter label=com.docker.compose.project=ci-a
docker network ls --filter label=com.docker.compose.project=ci-b
```

Compose labels let you **inspect** resources per project without guessing auto-generated container names. Volume names typically take the form `ci-a_test-data` and `ci-b_test-data`; advanced configuration options can alter naming conventions, though the lab does not use them.

Never write a cleanup script that deletes every volume "containing `ci` in its name." Always run `docker compose -p PROJECT down` with the **exact project ID**.

### 6.8. Cleaning Up Each Project Separately

Once testing is complete and **you have no reason to keep the lab's dummy data**:

```bash
docker compose -p ci-a down -v --remove-orphans
docker compose -p ci-b down -v --remove-orphans
```

The first command targets only resources belonging to project `ci-a`; the second targets `ci-b`, scoped by the Compose model. Because `test-data` is a **Compose-managed, non-external** named volume, `-v` deletes each project's test Redis data.

**Do not run these two commands on dev/production projects with volumes to keep.** When preserving data, run `docker compose -p PROJECT down` **without `-v`**.

## 7. Standard CI Lifecycle: Create → Validate → Test → Collect → Clean Up

Use a single project name variable across the entire workflow:

```mermaid
flowchart TD
    I["CI assigns unique ID per job/shard"] --> N["PROJECT=ci-..."]
    N --> C["docker compose -p PROJECT config --quiet"]
    C --> U["up -d --wait cache/DB/API"]
    U --> T["run --rm check"]
    T --> R["Save test results, sanitized logs"]
    R --> D["down -v for disposable project"]
    D --> E["Return exact test exit code"]
```

### 7.1. What Does Each Step Do?

| Step | Meaning | Outcome to verify |
| --- | --- | --- |
| Generate name | Assign a collision-free name per job/matrix | Valid and stable for the entire job |
| Config | Validate YAML and interpolation | `config --quiet` succeeds |
| Up | Stand up test services with isolated named volumes/networks | Dependencies healthy, no port conflicts |
| Test | Run one-off container or test command | Exit code reflects PASS/FAIL |
| Diagnostics | Collect test reports/logs safely | No leaked secrets, enough context to investigate |
| Down | Tear down only the disposable project | Zero impact on other jobs |
| Report | Return final exit status | Never mask a test failure with successful cleanup |

### 7.2. Shell Script with Cleanup Across All Exit Paths

The following example is for a **Bash shell on a CI runner with a Docker daemon**. Assume the platform provides numeric `CI_PROJECT_ID` and `CI_JOB_ID`. Do not run without those two variables set:

```bash
#!/usr/bin/env bash
set -Eeuo pipefail

: "${CI_PROJECT_ID:?CI_PROJECT_ID is required}"
: "${CI_JOB_ID:?CI_JOB_ID is required}"

PROJECT="ci-${CI_PROJECT_ID}-${CI_JOB_ID}"

cleanup() {
  original_status=$?
  trap - EXIT
  set +e

  # Only for a disposable CI job that owns this project.
  docker compose -p "$PROJECT" down -v --remove-orphans
  cleanup_status=$?

  if [ "$cleanup_status" -ne 0 ]; then
    echo "WARNING: Compose cleanup failed for this CI project" >&2
    if [ "$original_status" -eq 0 ]; then
      original_status="$cleanup_status"
    fi
  fi
  exit "$original_status"
}
trap cleanup EXIT

docker compose -p "$PROJECT" config --quiet
docker compose -p "$PROJECT" up -d --wait --wait-timeout 120 cache
docker compose -p "$PROJECT" run --rm -e RUN_MARKER="$PROJECT" check
```

**Design explanation:**

1. `set -Eeuo pipefail` catches many classes of errors early instead of silently continuing.
2. Both IDs are checked before building the project name; `ci-<number>-<number>` is valid if the ID source matches convention.
3. `PROJECT` is computed **once** and reused in every command.
4. `trap cleanup EXIT` attempts cleanup whenever the script exits, including when tests return non-zero while the shell can still execute traps.
5. `original_status=$?` captures the **pre-cleanup exit code**. If tests fail and cleanup succeeds, the script still returns the **test failure code**.
6. If tests pass but cleanup fails, the script reports a cleanup error and returns non-zero so leaked resources do not go unnoticed.
7. `-v` is appropriate only because the Redis volume here is **disposable CI data**. Depending on the environment, export logs/test artifacts to a safe location **before running down**.

**Limitation of trap:** If the runner is hard-killed, loses power, the Docker daemon hangs, or the host is terminated, the Bash trap may **never run**. Shared runners should also detect expired projects by **label/ID/age**, using ownership checks so active jobs are never deleted.

### 7.3. Never Let Cleanup Mask Test Results

**Anti-pattern:**

```bash
docker compose -p "$PROJECT" run --rm check
docker compose -p "$PROJECT" down -v
# If the script lacks fail-fast / exit-code preservation,
# down's success code can mask a test failure.
```

In scripts lacking exit-code handling, the final `down` command can return `0` and make the pipeline report PASS even though tests actually failed. Capture the exit code or use `set -e` with an appropriate trap; for multi-step flows with cleanup, the pattern in the previous section is clearer.

### 7.4. Collecting Logs Before Cleanup Without Printing Secrets

When tests fail, collect **sanitized logs** or test result artifacts:

```bash
docker compose -p "$PROJECT" ps -a
docker compose -p "$PROJECT" logs --no-color --tail=100 cache
```

Do not run full `docker compose config` or `docker inspect` and upload raw output to public artifacts when sensitive env vars or credentials exist. File-based Compose secrets keep values out of YAML, yet applications can still accidentally log tokens or private data.

Real CI should save JUnit XML, coverage, and scrubbed logs, then **always run cleanup**, even when tests fail.

## 8. GitHub Actions Example: Unique Project per Matrix Shard

Illustrative GitHub Actions workflow on a runner with Docker Engine:

```yaml
name: compose-integration

on:
  push:
  pull_request:

jobs:
  integration:
    runs-on: ubuntu-latest
    strategy:
      fail-fast: false
      matrix:
        shard: [alpha, beta]

    env:
      COMPOSE_PROJECT_NAME: ci-${{ github.repository_id }}-${{ github.run_id }}-${{ github.run_attempt }}-${{ matrix.shard }}

    steps:
      - uses: actions/checkout@v4

      - name: Validate Compose model
        run: docker compose -p "$COMPOSE_PROJECT_NAME" config --quiet

      - name: Start Redis dependency
        run: docker compose -p "$COMPOSE_PROJECT_NAME" up -d --wait --wait-timeout 120 cache

      - name: Run integration check
        run: docker compose -p "$COMPOSE_PROJECT_NAME" run --rm -e RUN_MARKER="$COMPOSE_PROJECT_NAME" check

      - name: Cleanup Compose project
        if: always()
        run: docker compose -p "$COMPOSE_PROJECT_NAME" down -v --remove-orphans
```

**Each ID serves a distinct role:**

- `github.repository_id` distinguishes repositories sharing infrastructure.
- `github.run_id` distinguishes workflow runs.
- `github.run_attempt` distinguishes workflow-level retries.
- `matrix.shard` distinguishes parallel branches (here intentionally `alpha`/`beta` with valid characters only).

Two shards may run on separate runners, yet should still **use distinct names**: never assume runners always have isolated Docker hosts. If you add multiple Compose jobs in the same workflow on a shared daemon, include **job identity** so two jobs both having shard `alpha` do not collide.

**Note:** `if: always()` ensures the cleanup step runs when earlier steps fail under normal workflow execution, but is not guaranteed if the runner is killed or the host disconnects. GitHub-hosted runners have their own VM lifecycle; self-hosted runners require extra vigilance against leftover resources.

### 8.1. Which Workflows Actually Need a Matrix?

If there is only **one** test job and no matrix, omit `matrix.shard` from the formula. If a matrix has version strings with dots like `3.12`, **do not insert the raw string into the project name**; transform it into e.g. `py312` or use a normalized shard slug.

For large matrices, if shard IDs are too long or contain arbitrary characters, the durable approach is a **CI-provided numeric ID/index** or a dedicated sanitizer rather than concatenating raw strings.

## 9. GitLab CI Example: Unique Project by Job ID

With a GitLab runner configured to run Docker/Compose against an appropriate Docker daemon, predefined CI variables can be used:

```yaml
stages:
  - test

compose_integration:
  stage: test
  script:
    - export COMPOSE_PROJECT_NAME="ci-${CI_PROJECT_ID}-${CI_JOB_ID}"
    - docker compose -p "$COMPOSE_PROJECT_NAME" config --quiet
    - docker compose -p "$COMPOSE_PROJECT_NAME" up -d --wait cache
    - docker compose -p "$COMPOSE_PROJECT_NAME" run --rm -e RUN_MARKER="$COMPOSE_PROJECT_NAME" check
  after_script:
    - export COMPOSE_PROJECT_NAME="ci-${CI_PROJECT_ID}-${CI_JOB_ID}"
    - docker compose -p "$COMPOSE_PROJECT_NAME" down -v --remove-orphans
```

**Important condition:** this snippet **illustrates the workflow**, not complete runner configuration. When using Docker-in-Docker, a remote Docker host, or container executors, you must also configure the Docker daemon, network/TLS, and permissions per CI platform rules; never assume a Docker socket exists merely because YAML contains `docker compose`.

In GitLab, `after_script` runs in a separate shell context, so the example **recomputes the exact project name** from stable CI IDs rather than expecting `script`'s `export` to persist. In pipelines with multiple runners/daemons, cleanup must also target the **exact Docker context/endpoint** used during creation.

On job retry, a new `CI_JOB_ID` normally produces a distinct project. Still monitor for killed old jobs leaving resources on the runner instead of letting a retry accidentally clean up an old project due to a name collision.

## 10. Designing for Parallel CI, Retries, and Shared Docker Hosts

### 10.1. Multiple Jobs in One Pipeline Should Not Accidentally Share a Project

Example:

```text
pipeline #204:
  job unit-test          -> ci-204-unit
  job integration-api    -> ci-204-api
  job integration-worker -> ci-204-worker
```

If all three run concurrently on one Docker daemon, per-job names prevent one job from calling `down` on another job's containers.

**Intentional exception:** a single job composed of multiple steps (start DB → run API tests → run migration tests) can **share one project throughout that job** because the steps share an environment. Do not change the project name at **every step**, as that would spin up unrelated stacks.

### 10.2. Retries Should Have an Explicit Strategy

Two strategies exist:

| Strategy | Naming approach | Trade-off |
| --- | --- | --- |
| Retry with **fresh environment** | Include attempt or new job ID | Avoids stale state; requires separate cleanup if an aborted attempt leaves resources behind |
| Retry in **same environment** | Keep old project name intentionally | Helpful when debugging old state, but tests may depend on leftover state; not a clean CI default |

For independent integration tests, a **fresh environment per retry** is easier to reproduce and compare. If keeping an old environment for debugging, mark ownership/TTL clearly and prevent any other job from reusing the name accidentally.

### 10.3. Running Many Projects Still Requires Load Limits

Unique names do not add CPU, RAM, or disk space. A runner running 30 PostgreSQL/RabbitMQ stacks concurrently can exhaust resources, causing healthcheck timeouts and flaky tests.

Combine with:

- Concurrency limits per Docker host/runner.
- Service resource limits appropriate to your Compose/Engine version.
- Minimal sets of services truly needed for tests; avoid booting the entire production topology for every unit test.
- Monitoring image/volume disk usage, I/O, network, and healthcheck times.
- Per-job cleanup plus policy-driven orphan reclamation.

Project names solve **identity collisions**, not **resource contention**.

## 11. Verifying Isolation with Labels and Compose Commands

Compose automatically attaches useful metadata labels, such as `com.docker.compose.project` and `com.docker.compose.service`, to manage resources per project.

Examples:

```bash
docker compose -p ci-a ps -a
docker compose -p ci-b ps -a

docker ps -a --filter label=com.docker.compose.project=ci-a
docker volume ls --filter label=com.docker.compose.project=ci-a
docker network ls --filter label=com.docker.compose.project=ci-a
```

`docker compose -p NAME ps -q cache` retrieves the **actual container ID of `cache`** instead of hardcoding container names.

On shared Docker hosts, be cautious with global pruning commands:

```bash
# DO NOT USE as default per-job cleanup:
docker system prune
docker volume prune
docker container prune
```

These commands operate across the **entire daemon**, not scoped to a single CI project. An "unattached" volume may still hold data another job needs for investigation.

### 11.1. Avoid Confusing Project Scope with Directory Names

Even if two CI jobs check out into directories both named `repo` under different workspaces, without `-p` Compose may infer the directory name and assign **both jobs the project name `repo`**.

Conversely, two checkouts using the same `compose.yaml` with `-p ci-a` and `-p ci-b` get two separate projects (unless intentionally sharing out-of-project resources like external volumes/bind paths).

Therefore, **never rely on checkout directory names** to separate jobs; derive the project name from **execution IDs**.

### 11.2. Compose Profiles and Project Names Are Orthogonal Dimensions

```yaml
services:
  cache:
    image: redis:7-alpine

  check:
    image: python:3.12-alpine
    profiles: ["test"]
```

- **Project name** defines a **separate resource group**: `ci-a`, `ci-b`.
- **Profile** determines **which services are selected** within a project.
- `docker compose -p ci-a run --rm check` does not create a new project just because `check` has a profile; it runs the test inside `ci-a`.

Do not use a profile name like `test` as a shared project name across all jobs and assume runs are isolated.

## 12. Safe Cleanup and Leftover Resource Edge Cases

### 12.1. `down` Does Not Delete Named Volumes by Default

```bash
docker compose -p ci-a down
```

This deletes project-managed containers and networks while **preserving named volumes** such as `ci-a_test-data`. That behavior is appropriate when keeping data for debugging or in long-lived dev environments.

However, CI needs **independent tests starting from a clean state**. If a retry reuses a name whose previous volume remains, tests may read stale data; thus **new names per job** and volume cleanup where permitted are both important.

### 12.2. `down -v` Is for Truly Disposable Data

```bash
docker compose -p ci-a down -v --remove-orphans
```

Use when:

- `ci-a` is a project **exclusively owned by the just-finished CI job**.
- Its named volumes contain disposable data with no reason to keep.
- No global `name` or `external` sharing causes data loss elsewhere.
- Logs/reports have already been collected.

With persistent self-hosted runners, a maintenance job can:

1. List CI projects by label or naming convention.
2. Cross-check job IDs with the CI system to see if they are still active.
3. Apply a grace period long enough for slow jobs and debug holds.
4. Confirm which containers/volumes/networks genuinely belong to expired projects.
5. Delete only with confirmed ownership and an inactive job.
6. Write an audit log and alert if cleanup fails.

**Never automatically delete every project prefixed with `ci-` without checking resource age and job status.** A project prefix is a search hint, not proof that every matching resource may be deleted.

## 13. Common Mistakes When Using Project Names in CI

| Symptom | Common cause | How to check/fix |
| --- | --- | --- |
| Job B wipes job A's database | Same project name or shared external volume | Check `-p`, volume labels, fixed `external`/`name` |
| `down` fails to remove running stack | Cleanup used a different project name than startup | Log **non-sensitive** project ID at each step; use a single variable |
| `port is already allocated` despite different `-p` | Same published host port | Drop `ports` for internal tests or allocate dedicated ports |
| `Conflict. The container name ... is already in use` | Fixed `container_name` declared | Remove `container_name` so Compose scopes names per project |
| Using `CI_COMMIT_REF_NAME` produces invalid name | Branch contains uppercase, slashes, or dots | Use numeric IDs or normalize refs; avoid raw strings |
| Rerun suddenly sees stale data | Retry reused project/volume after `down` without `-v` | New name per attempt or controlled disposable volume reset |
| Matrix shards A/B share cache | Formula lacks shard/job identity | Add a safe shard ID to the name |
| `COMPOSE_PROJECT_NAME` has no effect | Command passes `-p` which takes precedence | Check precedence and standardize on one naming source |
| Top-level `name: dev` causes all CI runs to collide | Pipeline omits `-p`/env override | Generate project name from CI IDs in every command |
| Two projects exist but test runner hits wrong DB | Connected to external network or fixed host address | Use service DNS on isolated network; audit `external`/host IPs |
| Shared image tag gets overwritten | Two jobs build/push the same `image: app:test` | Use immutable tags/digests/job-scoped tags |
| `docker compose run` passes yet CI reports FAIL | Cleanup failed or script mishandled exit codes | Capture statuses and separate test errors from cleanup errors |
| Test fails yet CI reports PASS | Cleanup returned exit 0 masking test error | Save test exit code before cleanup; use trap/always |
| `down -v` deletes data worth keeping | Volume was not disposable or project name collided | Inventory ownership; separate CI data from dev/production |
| CI runs out of disk despite unique project names | Many concurrent images/volumes or missed cleanups | Limit concurrency, audit old resources, clean up by owner |
| `ps` shows no containers from previous step | Inspecting wrong project or daemon | Check `-p`, Docker context/host, and project labels |
| `config` passes yet tests cannot connect | Valid model does not ensure healthy services or right network | Check `ps`, `logs`, healthchecks, and service-to-service tests |

### 13.1. Quick Investigation Sequence

1. **Verify Docker context/daemon:** do all steps run against the expected Docker host?
2. **Print non-sensitive project ID:** `echo "$PROJECT"` (ID only, never tokens).
3. **Check valid characters:** no slashes, dots, uppercase letters, or spaces.
4. **Confirm identical ID across all steps:** `config/up/run/down` all use `-p "$PROJECT"`.
5. **Inspect model:** `docker compose -p "$PROJECT" config --quiet`; avoid exposing secrets if printing full config.
6. **Inspect containers/networks/volumes by label:** verify actual resources match project ownership.
7. **Check shared resources:** host ports, bind mounts, external volumes/networks, fixed image tags.
8. **Check logs/health/test exit code:** separate config, dependency, test, and cleanup errors.
9. **Clean up only after confirming ownership:** never `prune` the whole daemon or delete another project.

## 14. Choosing Project IDs Across Different CI Systems

Never copy variable syntax verbatim from one CI platform to another.

| Platform | Typical ID sources | Illustrative formula |
| --- | --- | --- |
| GitHub Actions | Repository ID, run ID, run attempt, job/matrix identity | `ci-<repo>-<run>-<attempt>-<shard>` |
| GitLab CI | Project ID and job ID | `ci-<project>-<job>` |
| Jenkins | Normalized job name + build number + executor if needed | `ci-<job-id>-<build>-<executor>` |
| Internal CI | Orchestrator-assigned workspace/pipeline/job ID | `ci-<tenant>-<execution-id>` |
| Local parallel testing | Personal prefix + distinct test ID | `ci-user-a` and `ci-user-b` |

**Prerequisites:** these IDs must satisfy Compose naming rules and genuinely distinguish every execution that might share a daemon. In Jenkins, `JOB_NAME` can contain slashes/spaces, so normalize it or use a pipeline-generated safe ID. If an executor index is used while two Jenkins controllers share one Docker host, also namespace by controller/tenant to avoid collisions.

### 14.1. Never Embed Secrets in Project Names

This is the **wrong** choice:

```text
ci-<api-token>-<run-id>
```

The project name appears in resource names, labels, logs, and management commands. It is **not a place for secrets**. Use only non-sensitive identifiers such as job numbers, run IDs, shards, or controlled hashes.

### 14.2. Restricting Untrusted Code Execution

Project-scoped resources reduce operational collisions, but **do not stop** code inside containers from exploiting permissions granted to the runner/daemon. For pull requests from forks or untrusted sources:

- Never supply production secrets to untrusted workflows.
- Never mount the Docker socket or sensitive host paths into test containers.
- Prefer isolated disposable runners/VMs/daemons with strict network and credential policies.
- Grant least privilege to the CI identity, restricting image pushes or registry edits.
- Never assume `-p ci-unique` is a security sandbox.

## 15. Pre-Merge CI Configuration Checklist

- [ ] Project name is built from **CI execution IDs**, not solely from directory or branch names.
- [ ] Name uses only `a-z`, `0-9`, `_`, `-` and starts with a valid character.
- [ ] Matrix shards/jobs that may run concurrently on the same daemon have **distinct names**.
- [ ] Retries are distinguished when a fresh environment is required.
- [ ] Every `config/up/run/ps/logs/down` command uses the **same project name** within a job.
- [ ] No fixed `container_name` is set in Compose files used for parallel CI.
- [ ] No fixed host ports are published when the test runner only needs internal service DNS.
- [ ] No accidental `external` volumes/networks or fixed `name` attributes cause data/network sharing.
- [ ] Bind mounts and workspaces are separated per job without unintended shared writable paths.
- [ ] Image tags are not overwritten across concurrent jobs; build cache and versions are controlled.
- [ ] Meaningful healthchecks exist for dependencies, and the test runner returns standard exit codes.
- [ ] Cleanup runs in an always/finally/trap handler even when tests fail.
- [ ] Cleanup preserves the **test failure code** and surfaces when cleanup itself fails.
- [ ] `down -v` is used only when **every named volume in the project is disposable**.
- [ ] Neither `docker system prune` nor `docker volume prune` is used as per-job cleanup.
- [ ] A plan exists to detect and reclaim orphan resources if a runner is hard-killed.
- [ ] No secrets or sensitive URLs appear in project names, config, or CI logs.
- [ ] Two concurrent projects have been tested to verify network/data/host-port isolation.

## 16. Self-Check Questions and Answers

**Question 1.** Two CI jobs run `docker compose up -d` from separate workspaces, both with checkout folder name `repo`, on the same Docker daemon. What is the risk?

**Answer:** If Compose infers the project name from the folder name and no other naming source is set, both may get project `repo`, sharing containers/volumes/networks or deleting each other's resources. Pass a job-unique `-p` or `COMPOSE_PROJECT_NAME`.

**Question 2.** Which takes precedence when both `-p ci-123` and top-level `name: local-default` are present?

**Answer:** `-p ci-123` takes higher precedence.

**Question 3.** Is `Feature/Login` a valid project name?

**Answer:** No. It contains uppercase letters and `/`. Use numeric IDs or a normalized string like `ci-123-456`.

**Question 4.** Projects `ci-a` and `ci-b` both declare `ports: ["8080:80"]` on the same Docker host. Can they run concurrently?

**Answer:** Not if both bind the exact same host IP/port/protocol `8080`. Different project names do not namespace host ports. Omit publishing or use separate/dynamic host ports.

**Question 5.** Why can the `test-data:` volume in the lab exist separately for two projects?

**Answer:** It is a Compose-managed named volume with no fixed `name` or `external: true`; Compose prefixes it with the project name, giving each project its own data store.

**Question 6.** What happens if `container_name: fixed-cache` is added?

**Answer:** Fixed container names share the Docker daemon namespace, causing collisions when two projects try to create a container with that name. Avoid it in parallel CI.

**Question 7.** Why is `docker compose -p ci-a run --rm -e RUN_MARKER=B check` expected to FAIL in the lab?

**Answer:** Project `ci-a` already holds marker A in Redis. Test B targeted the **wrong project (`ci-a`)**, detected data owned by another marker, and exited non-zero.

**Question 8.** If tests only connect from `check` to `cache:6379`, must Redis port 6379 be published to the host?

**Answer:** No. Service DNS and each project's default network suffice for internal communication.

**Question 9.** Does `docker compose -p ci-a down` delete the named volume `test-data` by default?

**Answer:** No. Plain `down` keeps named volumes; `down -v` deletes non-external volumes belonging to the project.

**Question 10.** Why must two concurrent matrix shards not share the same project name?

**Answer:** They can manage the same containers/volumes/networks and tear down each other's resources; include shard/job identity in the project ID.

**Question 11.** Should a job retry reuse the old project name or use a new one?

**Answer:** For independent integration tests, prefer a new name with the attempt/job ID to avoid stale state; intentional reuse is only for debugging with controlled ownership.

**Question 12.** A test job fails, yet `down -v` returns 0. How do you prevent the pipeline from reporting PASS?

**Answer:** Save the test exit code or use an appropriate shell trap so cleanup runs while the script still exits with the test failure code. Never let the final command mask the test result.

**Question 13.** If a job receives `SIGKILL` before cleanup, does `trap EXIT` guarantee the project is deleted?

**Answer:** No. You need an expired-resource reclamation policy or disposable runners, verifying the job has stopped before reclaiming the project.

**Question 14.** Is an external volume attached to two projects isolated by `-p`?

**Answer:** No. `external: true` references a resource outside Compose lifecycle management; if both use the same external volume name, they share data.

**Question 15.** Why is a project name not a security boundary?

**Answer:** It is used for naming and resource management, while the Docker daemon/host/socket, external networks, bind paths, and permissions may still be shared. Untrusted code requires runner/daemon isolation and real access controls.

**Question 16.** When GitHub Actions matrix uses shards `alpha`/`beta`, why does the naming formula include `run_id`, `attempt`, and `shard`?

**Answer:** To distinguish runs, retries, and parallel branches—preventing both concurrent collisions and stale data on retries.

**Question 17.** Should an API token or password be placed in the project name to ensure "absolute uniqueness"?

**Answer:** No. Project names appear in metadata, resource names, and logs and must never hold secrets. Use sufficiently unique, non-sensitive CI IDs.

**Question 18.** Does setting a unique `-p` solve two jobs building the same mutable image tag `app:test`?

**Answer:** No. Images/tags reside in the daemon's shared image store; use unique tags/digests or non-overwriting build/pull strategies.

## 17. Summary

- **Project name is Compose's resource management boundary**, separating containers, networks, and named volumes per stack.
- In parallel CI, **every job/shard that may run independently on the same daemon must have its own project name**.
- **`-p` has the highest precedence**, followed by `COMPOSE_PROJECT_NAME`, top-level `name:`, and the directory name.
- **Derive names from CI IDs** such as project/repository, run/pipeline, attempt/job, and matrix shard; keep the name valid and consistent from startup through cleanup.
- **Never rely on checkout folder names or raw branch names** to avoid collisions and invalid characters.
- **Never assume every resource is isolated:** host ports, bind mounts, external resources, fixed `container_name`, image tags, and the Docker daemon remain shared.
- **Internal tests need no host ports.** Use Docker service DNS and container ports on the project network.
- **`up --wait` + `run --rm`** supports readiness and exit-status testing; **`down -v`** is only for verified disposable CI volumes.
- **Cleanup should run whenever possible and must never mask test exit codes.** Killed runners can still leave orphan resources.
- **Project names are not security sandboxes.** For untrusted code, isolate privileges/runners/daemons rather than merely adding a `ci-` prefix.

### Official References

- [Docker Docs — Specify a project name](https://docs.docker.com/compose/how-tos/project-name/)
- [Docker Docs — Compose application model](https://docs.docker.com/compose/intro/compose-application-model/)
- [Docker Docs — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/)
- [Docker Docs — Docker Compose volumes](https://docs.docker.com/reference/compose-file/volumes/)
- [Docker Docs — Docker Compose networks](https://docs.docker.com/reference/compose-file/networks/)
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Docs — docker compose run](https://docs.docker.com/reference/cli/docker/compose/run/)
- [Docker Docs — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/)
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [GitHub Docs — Contexts reference](https://docs.github.com/en/actions/reference/contexts-reference)
- [GitLab Docs — Predefined CI/CD variables](https://docs.gitlab.com/ci/variables/predefined_variables/)

A reliable Docker Compose CI workflow requires two consistencies: **different projects across independent jobs**, and the **same project across all steps of one job**. By combining CI-derived unique names, internal testing over service DNS, controlled disposable volumes, and failure-preserving cleanup, you significantly reduce flaky tests and the risk of one pipeline corrupting another pipeline's data or resources.
