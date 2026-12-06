# Cleaning Up Resources Even When Tests Fail or Jobs Are Cancelled

> **Chapter:** Testing and CI  
> **Module:** DEVOPS_DOCKER_COMPOSE — Using Docker Compose to declare and operate multi-container applications with services, networks, volumes, environment variables, and healthchecks. Practicing reproducible development or integration test stacks, handling dependencies, secrets, persistent data, and runtime incidents.

An integration test pipeline can spin up PostgreSQL, Redis, a message broker, an API, a worker, and a test runner with Docker Compose. When every check passes, cleaning up looks simple: run `docker compose down`. But what happens when `pytest` or `psql` exits with an error, a developer clicks **Cancel workflow**, a runner loses network connectivity, or the CI host is killed mid-run?

If cleanup sits only on the **final line after the happy path**, it is easily skipped. Consequences include orphan containers, named volumes filling disks, leftover networks, host port collisions, test data leaking into later jobs, and flaky CI runs. Worse, an unscoped cleanup command can accidentally wipe another job's database.

The solution must satisfy **four contracts simultaneously**:

1. **Return the true test result:** when tests fail, the pipeline must fail—never masked by a successful `down` exit code.
2. **Clean up intentionally:** label job resources with a unique Compose project name; delete only what the job owns.
3. **Capture evidence before deleting:** save logs, statuses, and test reports so errors can be diagnosed after containers vanish.
4. **Accept cleanup limits:** `trap`, `finally`, or CI cleanup steps are **best effort**; when machines die or processes receive `SIGKILL`, you need TTLs and leftover-resource reclamation.

This lesson combines theory, a command matrix, a **PostgreSQL + one-shot test** lab capable of intentionally returning `exit 23`, an exit-code-preserving Bash script, GitHub Actions/GitLab CI examples, and a runbook for cancelled jobs.

## 1. Learning Objectives and Scope

After this lesson, you will be able to:

1. Distinguish **test container exit**, **Compose command exit**, **CI step/job exit**, and **cleanup exit**.
2. Use `docker compose up --exit-code-from tests` to capture the finite test service's result.
3. Write Bash `trap ... EXIT` alongside `SIGINT`/`SIGTERM` handling to save logs and run cleanup even when tests exit non-zero.
4. Explain how `set -e`, `|| true`, or a trailing `down` command can lose test results if misused.
5. Choose among `down`, `down --volumes`, `--remove-orphans`, and `run --rm` by ownership without deleting shared data.
6. Generate a **unique Compose project name per CI job**, never sharing one static project name across parallel jobs.
7. Configure CI cleanup steps with conditions like `if: always()`, while recognizing when they still cannot run.
8. Distinguish **graceful job cancellation**, **`SIGKILL` process termination**, and **runner loss**, plus how to reclaim long-lived orphan resources.
9. Collect logs and test reports without leaking secrets or sensitive data into artifacts.
10. Practice both pass and fail paths and verify afterward that no containers, networks, or volumes **from the lab project** remain.

**Prerequisites:** Docker Engine/Docker Desktop and Docker Compose V2:

```bash
docker compose version
docker version
```

The lab uses `postgres:16-alpine` and Bash on Linux/macOS/WSL/Git Bash. The GitHub Actions example uses an Ubuntu runner with the Docker CLI; other CI systems require preconfigured Docker Engine and Compose. Never run this lab on projects or databases holding real data.

## 2. Why Is Cleanup Part of the Test Outcome?

A typical pipeline:

```text
Checkout source code
      |
      v
docker compose up -d db cache broker
      |
      v
Wait for healthy / run migrations
      |
      v
Run integration tests
      |
      +---- PASS --------+
      |                  |
      +---- FAIL --------+----> Collect logs/reports
      |                  |            |
      +---- CANCEL ------+            v
                                  Clean up resources
                                       |
                                       v
                                Return exact exit code
```

If written as:

```bash
set -e
docker compose up -d
docker compose run --rm tests
docker compose down
```

then `set -e` exits the script immediately if `tests` returns non-zero, so `docker compose down` never runs. Simply removing `set -e` does not fix it either: if cleanup is the **last command** and returns 0, the shell script reports success even though tests failed.

### 2.1. Four Distinct Outcomes to Keep Separate

| Outcome | Example | Meaning |
|---|---|---|
| **Test exit code** | `tests` exits `23` | Test runner reported assertion/SQL failure |
| **Compose exit code** | `docker compose up --exit-code-from tests` returns non-zero | CLI propagated/orchestrated the test result per flags |
| **Cleanup exit code** | `down` returns 0 or non-zero | Whether resource removal succeeded |
| **CI job status** | success/failure/cancelled/timed out | CI platform's overall status, potentially reflecting cancellation or timeout |

A sound strategy **saves the test exit code first**, cleans up resources, and then returns the test result. If tests passed yet cleanup failed, the job should usually fail or alert to prevent resource leaks on shared runners.

### 2.2. Scenarios Easily Missed

| Scenario | Is trailing cleanup reliable? | What to do |
|---|---|---|
| Tests pass | Usually reaches the end | Still check cleanup exit code |
| Tests fail with `set -e` enabled | **No** | `EXIT trap` or `finally` |
| Test container exits non-zero while Compose runs detached | Masked by `up -d` | Capture exact test service exit code |
| User presses Ctrl+C | Can interrupt the script | Trap `SIGINT` + `EXIT`, allow time to clean up |
| CI sends `SIGTERM` | Can run trap **if process still has a window** | Trap `TERM`, dedicated CI cleanup step |
| CI job hard-killed with `SIGKILL` | **No** | Runner-level teardown and orphan-scanning janitor |
| Runner/host loses power | **No** | TTLs, isolated runners, scheduled janitor |
| CI artifact upload fails | Must not block cleanup | Independent cleanup step with `always`/equivalent |
| Two jobs share one Compose project | One cleanup wipes the other's resources | Unique project names, avoid shared volumes/networks |

## 3. Using the Compose Project as the Ownership Boundary

### 3.1. Each Job Needs Its Own Project Name

Compose groups resources by project. Running:

```bash
docker compose -p ci-job-123 up -d
```

applies project management labels to containers, networks, and named volumes created by Compose. Service name `db` stays unchanged while actual resource names get the project prefix. Multiple CI jobs can run the exact same Compose model without deleting each other's containers or networks.

Equivalently, export:

```bash
export COMPOSE_PROJECT_NAME=ci-job-123
docker compose up -d
```

**Never assume that changing profiles, branch names, or working directories alone provides isolation.** Design a project name that is **unique, valid, and constant across every step of the same job**.

### 3.2. Names Must Be Unique and Consistent

Suggested CI naming:

```text
ci-<run-id>-<attempt>-<job-key>
```

For example `ci-981234567-2-integration`. For parallel matrix pipelines, append distinct matrix shard/job identifiers. Avoid raw branch names because they can contain `/`, spaces, uppercase letters, or disallowed Compose project characters.

**Never generate a new random project name in each step**: if the test step creates project A while cleanup targets project B, A leaks. Set it via **job-level environment** or pass one explicit shared value.

### 3.3. Project Names Do Not Isolate Everything

| Resource | Normally project-scoped? | Pitfall |
|---|---|---|
| Compose-managed containers | Yes, by project | Fixed `container_name` can collide |
| Default / Compose-created networks | Usually yes | Shared `external` network is not isolated |
| Compose-managed named volumes | Usually project-prefixed | `name: fixed_shared`/`external` causes sharing |
| Fixed published host ports | **No** | Two projects binding `127.0.0.1:5432` collide |
| Host-path bind mounts | **No** | Two jobs writing one host directory corrupt data |
| Docker images/build cache | **Not completely** | Same tag/cache can be shared across jobs |
| Host/CI secrets | Depends on config | Project names alone do not isolate permissions |

In the lab, the database **publishes no host ports** and uses a named volume without a custom `name:`, avoiding collisions during concurrent runs.

## 4. Which Cleanup Command Deletes What?

| Command | Containers | Compose networks | Named volumes | Images/build cache |
|---|---|---|---|---|
| `docker compose stop` | Stops, **does not remove** | Kept | Kept | Kept |
| `docker compose rm -f` | Removes **stopped** service containers in scope | Usually kept | Kept unless option specified | Kept |
| `docker compose down` | Stops and removes project containers | Removes Compose-managed project networks as appropriate | **Kept by default** | Kept by default |
| `docker compose down --remove-orphans` | Like `down`, plus project-labeled orphan Compose containers | Project-scoped | Kept by default | Kept |
| `docker compose down --volumes` | Like `down` | Project-scoped | **Removes Compose-model named volumes and associated anonymous volumes**, excluding `external` volumes per management rules | Kept by default |
| `docker compose down --volumes --remove-orphans` | Combines both flags | Project-scoped | Removes scoped volumes | Kept by default |
| `docker compose run --rm tests` | Removes the **one-off test container** on normal completion | Does not tear down whole project | Does not wipe all volumes | Kept |
| `docker compose build` | No cleanup | No cleanup | No cleanup | Creates/updates images and cache |

**Ownership notes:**

- `--remove-orphans` deletes containers labeled with this Compose project whose service **no longer exists** in the current model. Sharing a project name can make it delete containers belonging to another person's workflow.
- `--volumes` must be used only when you know volumes hold **disposable test data**, never production PostgreSQL or shared multi-job data.
- Volumes declared `external: true` are not managed/deleted by Compose `down -v`. However, that does not protect them from manual Docker CLI commands.
- `down` does not wipe all build cache, images, host bind sources, or manually created objects. Never run `docker system prune -a --volumes` on a shared runner just to "clean up one job."

### 4.1. Cleanup Order: Save Evidence First

Typically:

```text
Tests finish (pass/fail)
       |
       v
Record test/CI exit status
       |
       v
Capture docker compose ps -a
       |
       v
Capture docker compose logs --no-color --timestamps
       |
       v
Collect test reports (JUnit/coverage) if present
       |
       v
docker compose down [permitted flags only]
       |
       v
Return original status / report cleanup failure
```

Once containers are removed, logs via Compose may no longer be accessible. To keep logs for investigation, capture them **before** running `down`, or ship them to an external logging backend per policy.

## 5. Receiving the Accurate Exit Code from Test Containers

### 5.1. Why Isn't `up -d` a Pass Signal?

```bash
docker compose up -d
```

Detached commands mainly create/start services and return. A `tests` service can start, run for a few seconds, and hit `exited (23)` **after** `up -d` already returned 0. CI must never interpret `up -d`'s status as passing assertions.

### 5.2. Foreground Mode with `--exit-code-from`

For a one-shot `tests` service:

```bash
docker compose up --abort-on-container-exit --exit-code-from tests
```

`--exit-code-from tests` tells Compose to return **`tests`'s exit code** as the command's exit status, while implying stopping the stack when any container exits (`--abort-on-container-exit`). Never combine `-d` with `--abort-on-container-exit`: detached mode conflicts with this orchestration.

In runs where a dependency unexpectedly exits before the test runner, orchestration behavior and exit codes can differ from normal runs; read logs and per-container states rather than trusting the final code alone.

### 5.3. `docker compose run --rm` as an Alternative

```bash
docker compose up -d db
docker compose run --rm tests
```

`run --rm` forwards the command's exit code from the one-off container and deletes the test container on normal completion. However, `db`, networks, volumes, and supporting services still need a separate `down`. If the runner is killed before `--rm` finishes, the one-off container may still require reclamation.

Choose `run --rm` to run isolated test commands against a live stack; choose `up --exit-code-from tests` when you want Compose to manage startup and teardown around a single one-shot integration test.

## 6. Lab: PostgreSQL and a Test Job That Can Intentionally Fail

This lab requires **no external app code**, using only the PostgreSQL image and its bundled `psql` client. The goal is reproducing **a passing test**, **a test exiting 23**, and observing cleanup preserve the exact exit code. All databases/credentials are dummy data; no ports are published.

### 6.1. Directory Structure

```text
compose-ci-cleanup-lab/
  compose.yaml
  run-ci.sh
  artifacts/   # created by script; do not commit logs
```

In Bash or WSL:

```bash
mkdir -p compose-ci-cleanup-lab
cd compose-ci-cleanup-lab
```

On Windows PowerShell you can create the directory and use **WSL/Git Bash** to execute `run-ci.sh`. The shell script in Section 8 uses Bash syntax and cannot run directly as a `.ps1` file.

### 6.2. Complete `compose.yaml`

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: lab
      POSTGRES_PASSWORD: lab-only-not-a-secret
      POSTGRES_DB: labdb
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U lab -d labdb"]
      interval: 3s
      timeout: 3s
      retries: 20
      start_period: 5s
    restart: "no"

  tests:
    image: postgres:16-alpine
    depends_on:
      db:
        condition: service_healthy
    environment:
      PGPASSWORD: lab-only-not-a-secret
      LAB_FAIL: "${LAB_FAIL:-0}"
    command:
      - /bin/sh
      - -ec
      - |
        echo "TEST_STARTED"
        psql -h db -U lab -d labdb -v ON_ERROR_STOP=1 \
          -c "SELECT 1 AS db_connected;"
        psql -h db -U lab -d labdb -v ON_ERROR_STOP=1 \
          -c "CREATE TABLE IF NOT EXISTS ci_marker (id integer PRIMARY KEY);" \
          -c "INSERT INTO ci_marker (id) VALUES (1) ON CONFLICT (id) DO NOTHING;"
        if [ "$$LAB_FAIL" = "1" ]; then
          echo "TEST_FAILED_INTENTIONALLY_EXIT_23" >&2
          exit 23
        fi
        echo "TEST_PASSED"
    restart: "no"

volumes:
  db_data: {}
```

**Detailed explanation:**

- `db` uses a TCP healthcheck so Compose waits until PostgreSQL accepts connections before starting `tests`.
- `tests` reuses `postgres:16-alpine` for `psql`, reaching the database via hostname **`db`** and default port 5432 on the Compose network.
- `LAB_FAIL` is interpolated from **Compose's invocation environment**: `${LAB_FAIL:-0}` defaults to `0`, and when `1` the test intentionally exits **23**.
- Inside `command`, write `$$LAB_FAIL` instead of `$LAB_FAIL` so Compose passes a **literal dollar sign** to the shell inside the container. Writing a single dollar makes Compose interpolate from the host prematurely.
- `ON_ERROR_STOP=1` ensures SQL errors cause `psql` to exit non-zero. `/bin/sh -e` also aborts on failed commands outside standard shell exceptions.
- `ci_marker` and `ON CONFLICT DO NOTHING` show the job wrote to the named volume without duplicating rows across repeated runs on the same database.
- `restart: "no"` ensures finite jobs do not restart infinitely on failure or success.
- No `container_name`, `ports`, or `volumes: name: fixed` are used; run isolation relies on **Compose project name**.

Note: the demo password is written directly in YAML solely so the lab runs self-contained with zero sensitive data. Production must supply credentials via secure secrets or identity mechanisms; never copy this pattern.

### 6.3. Validate the Model Before Running

```bash
docker compose config --quiet
docker compose config --services
```

Expect `db` and `tests`. In real projects with secrets, never upload full `docker compose config` or `docker inspect` output because it can expose credentials.

### 6.4. Manual Run Without a Trap

To observe exit codes manually, **use only a temporary dedicated lab project**, e.g.:

```bash
export COMPOSE_PROJECT_NAME=ci-lab-manual-demo
LAB_FAIL=0 docker compose up --abort-on-container-exit --exit-code-from tests
echo "compose exit: $?"
docker compose ps -a
docker compose down --volumes --remove-orphans
```

Expect `tests` to print `TEST_PASSED` and Compose to exit 0. Because this is a **manual step** without a trap, you must call `down` explicitly even on errors. Never use manual steps as a main CI workflow.

To observe a manual failure:

```bash
export COMPOSE_PROJECT_NAME=ci-lab-manual-fail
LAB_FAIL=1 docker compose up --abort-on-container-exit --exit-code-from tests
echo "compose exit: $?"
docker compose ps -a
docker compose logs --no-color tests
docker compose down --volumes --remove-orphans
```

Normally Compose reflects **exit 23** from the test runner. To guarantee cleanup even when a command fails under `set -e`, use the pattern in the next section.

## 7. Safe Bash Pattern: Capture Exit Status Before Cleanup

### 7.1. Why Use `trap ... EXIT`?

A shell exits when:

- It reaches the end of the script.
- A command returns non-zero while `set -e` is active.
- The script calls `exit`.
- A signal handler calls `exit`.

`trap ... EXIT` runs cleanup before Bash terminates whenever **the shell is still alive and able to execute traps**. This handles ordinary test failures well, though it **cannot catch `SIGKILL`**, power loss, or hard runner timeouts.

### 7.2. Exit Code Preservation Rule

```bash
cleanup() {
  result=$?
  # Collect logs, docker compose down ...
  exit "$result"
}
trap cleanup EXIT
```

`result` **must be assigned at the very start of the handler** to capture the status of the command that triggered exit. Running `docker compose down` before reading `$?` captures cleanup's exit code, risking a false pass when tests fail.

Reset the `EXIT` trap before leaving the handler so `exit` inside cleanup does not re-trigger it.

### 7.3. Signal Handlers Do Not Replace External Reclamation

```bash
trap 'exit 130' INT
trap 'exit 143' TERM
trap cleanup EXIT
```

`130` conventionally represents `SIGINT` (128+2); `143` represents `SIGTERM` (128+15). CI providers often display cancelled jobs as **cancelled** rather than exit 130/143 failures.

While Bash waits on a foreground child like `docker compose up`, trap handling can be delayed until the child changes state. If the runner kills the whole process tree immediately, handlers may lack time to finish. Thus **CI-level cleanup steps** and orphan reclamation on persistent runners remain essential.

## 8. Complete `run-ci.sh`: Both Pass and Fail Capture Logs and Clean Up

Create `run-ci.sh` alongside `compose.yaml`:

```bash
#!/usr/bin/env bash
set -Eeuo pipefail

# For lab use only. In CI, project names should come from job-level env.
export COMPOSE_PROJECT_NAME="${COMPOSE_PROJECT_NAME:-ci-lab-$(date +%s)-$$}"

# Store logs per project to avoid overwriting across runs.
ARTIFACT_DIR="${ARTIFACT_DIR:-./artifacts/${COMPOSE_PROJECT_NAME}}"
mkdir -p "$ARTIFACT_DIR"

echo "Project: $COMPOSE_PROJECT_NAME"
echo "Diagnostics directory: $ARTIFACT_DIR"

cleanup() {
  local result=$?
  trap - EXIT INT TERM
  set +e

  echo "Collecting logs before cleanup..."
  docker compose ps -a >"$ARTIFACT_DIR/compose-ps.txt" 2>&1
  docker compose logs --no-color --timestamps >"$ARTIFACT_DIR/compose-logs.txt" 2>&1

  echo "Removing resources for project: $COMPOSE_PROJECT_NAME"
  docker compose down --volumes --remove-orphans
  local cleanup_result=$?

  if [ "$cleanup_result" -ne 0 ]; then
    echo "CLEANUP_FAILED code=$cleanup_result" >&2
    # Tests passed yet cleanup failed: do not report job passing.
    if [ "$result" -eq 0 ]; then
      result=$cleanup_result
    fi
  fi

  echo "Final status: $result"
  exit "$result"
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

docker compose config --quiet
docker compose up --abort-on-container-exit --exit-code-from tests
```

**Key points:**

1. `COMPOSE_PROJECT_NAME` is generated once if unset using a timestamp and Bash PID to reduce lab collisions. In real CI, use one **stable job identifier** across both execution and cleanup; never rely on PIDs across separate shells.
2. `set -Eeuo pipefail` enforces strict Bash error handling; this is not PowerShell syntax.
3. Before cleanup, the script collects `ps -a` and project logs, not the entire Docker daemon.
4. `docker compose down --volumes --remove-orphans` is **valid solely because the lab project is isolated** and named volume `db_data` holds disposable test data.
5. When tests exit 23, `result=23` is preserved; `down` succeeding does not turn the test code into 0.
6. If tests pass yet `down` fails, the script returns cleanup's non-zero code to surface leaked resources.
7. Here, log-collection errors are recorded in output files without blocking `down`; logs are vital evidence, yet should not prevent final resource teardown.
8. Never run `docker compose down` on projects with shared/external sensitive volumes without verifying ownership. Even with unique project names, fixed volumes or host paths can still be shared.

### 8.1. Why Not Use `docker compose down || true`?

In best-effort cleanup, you **do not want** a cleanup error to overwrite a test failure. Yet appending `|| true` unconditionally masks a failed `down` even when tests pass, leaving a green job that leaked resources on the runner. The pattern above preserves test failure codes while promoting cleanup failure when tests passed.

If CI policy prefers always keeping the **test result** primary and alerting **cleanup failures** via separate monitoring, choose that explicitly. What matters is an **intentional policy**, not accidental command ordering.

## 9. Running the Lab: Comparing Pass and Fail Branches

### 9.1. PASS Branch

In Bash from the lab directory:

```bash
LAB_FAIL=0 bash ./run-ci.sh
echo "script exit: $?"
```

Expected:

```text
TEST_STARTED
...
TEST_PASSED
...
Removing resources for project: ci-lab-...
Final status: 0
script exit: 0
```

Once finished, two diagnostic files exist under `artifacts/<project>/`:

```text
compose-ps.txt
compose-logs.txt
```

`compose-logs.txt` holds logs from both `db` and `tests`; inspect them with a text editor. **Never upload these files as public artifacts when real workloads contain credentials, tokens, or user data.**

### 9.2. Intentional FAIL Branch

```bash
LAB_FAIL=1 bash ./run-ci.sh
echo "script exit: $?"
```

Expect the `tests` logs to contain:

```text
TEST_FAILED_INTENTIONALLY_EXIT_23
```

and the script to print:

```text
Final status: 23
script exit: 23
```

Exit code 23 is a **synthetic failure code intentionally triggered by the lab**. Crucially, cleanup still ran, logs were captured beforehand, and the failure code **was not overwritten by `down` returning 0**.

Do not run the script inside an outer shell with `set -e` enabled and expect `echo "script exit: ..."` to run after the script returns 23; an outer `set -e` stops immediately. CI detects the non-zero exit code as job failure while script logs still show `Final status: 23`.

### 9.3. Verifying No Containers/Volumes of the Project Remain

The script prints the project name and embeds it in the artifact folder name. Assuming the run used `ci-lab-123-456`, verify **after the script finishes**:

```bash
docker compose -p ci-lab-123-456 ps -a
docker volume ls --filter "label=com.docker.compose.project=ci-lab-123-456"
docker network ls --filter "label=com.docker.compose.project=ci-lab-123-456"
```

Replace the example name with the actual printed name. Normally no lab containers, networks, or volumes remain. Label filtering can vary depending on how volumes/networks were created and Compose/Engine versions; cross-check `down` output rather than assuming one filter proves everything is clean.

Never delete every volume shown by `docker volume ls`. If any resource remains, verify its **project label, creator, and owner** before removing manually.

### 9.4. Running from Windows PowerShell

You can run `run-ci.sh` via WSL or Git Bash. Passing variables when invoking WSL/Git Bash:

```powershell
# Example when bash is on PATH and shares the Docker context.
$env:LAB_FAIL = "1"
bash ./run-ci.sh
$LASTEXITCODE
Remove-Item Env:LAB_FAIL
```

Do not paste Bash syntax `LAB_FAIL=1 bash ...` into PowerShell 5.1 expecting it to work. Bash's `trap EXIT` is also different from PowerShell's `finally`; use the matching shell for the script.

## 10. Job Cancellation: `SIGINT`, `SIGTERM`, `SIGKILL`, and Runner Crashes

### 10.1. Soft Cancellation vs. Hard Termination

| Scenario | Chance for in-process cleanup? | Guaranteed? |
|---|---|---|
| Test assertion fails, shell stays alive | **Yes**, via `EXIT trap`/`finally` | High if script/runner behave normally |
| User presses Ctrl+C | Possible, via `SIGINT` | Not absolute; depends on process group/terminal |
| Runner sends `SIGTERM` with grace period | Possible, via `SIGTERM` | Depends on grace window and child processes |
| Runner sends `SIGKILL` | **No** | Traps never run |
| Host loses power / daemon crashes / disk full | Unreliable | Requires external recovery/reclamation |
| CI job cancelled while runner stays alive | CI may run cleanup step | Depends on CI provider, timeouts, and runner state |

A signal handler runs only if the process **receives the signal, gets CPU time, and is allowed to finish**. No Bash command guarantees 100% cleanup after `SIGKILL`.

### 10.2. Never Kill a Shared Docker Daemon to Test Traps

To test cancellation, run the lab on a dedicated runner/VM and trigger **cancel workflow** in the CI UI, then inspect leftover containers/volumes. Never reboot or kill a Docker daemon shared across teams/projects just to "test trap."

### 10.3. Multi-Layer Protection Against Runner Crashes

Strong setups layer defenses:

1. **Unique project names** so cleanup never deletes another job's resources.
2. **`EXIT trap`/`finally`** inside scripts when execution can still run.
3. **CI-level cleanup steps** running even on test failure/cancellation per platform support.
4. **Timeouts** for both jobs and cleanup so nothing hangs indefinitely.
5. **Ephemeral runners** where feasible: the entire VM/host is destroyed post-job, preventing resource accumulation.
6. **Scheduled janitor** on persistent runners, targeting only projects with verified labels, ownership, TTLs, and inactive job status.
7. **Disk/port/volume monitoring** and alerts when leftover CI projects climb.

That final layer is never "cron running `docker system prune`": it is a strictly scoped, conditional reclamation job that protects other environments.

## 11. GitHub Actions: Cleanup Step Even When Tests Fail

Example workflow when the lab `compose.yaml` sits at the **repository root** (if in a subfolder, set `working-directory` on relevant steps):

```yaml
name: Compose integration test

on:
  push:
  pull_request:

jobs:
  integration:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    env:
      COMPOSE_PROJECT_NAME: ci-${{ github.run_id }}-${{ github.run_attempt }}-integration

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Validate Compose model
        run: docker compose config --quiet

      - name: Run integration tests
        run: docker compose up --abort-on-container-exit --exit-code-from tests

      - name: Collect diagnostics
        if: ${{ always() }}
        run: |
          mkdir -p artifacts
          docker compose ps -a > artifacts/compose-ps.txt 2>&1 || true
          docker compose logs --no-color --timestamps > artifacts/compose-logs.txt 2>&1 || true

      - name: Upload diagnostics
        if: ${{ always() }}
        uses: actions/upload-artifact@v4
        with:
          name: compose-diagnostics
          path: artifacts/
          if-no-files-found: ignore

      - name: Cleanup Compose project
        if: ${{ always() }}
        run: docker compose down --volumes --remove-orphans
```

**Why is this workflow structured this way?**

- `COMPOSE_PROJECT_NAME` is a **job-level env**; creation, logging, and cleanup all target one project.
- `github.run_id` and `github.run_attempt` prevent collisions across workflow reruns; an independent integration job adds `-integration`. For matrix jobs, include distinct shard identifiers.
- The test step omits `continue-on-error: true`, which would hide job errors.
- `Collect diagnostics` runs **before** cleanup so logs are not lost.
- `if: always()` tells GitHub Actions to run these steps even when earlier steps fail or the workflow is cancelled, **as long as the runner/job can still execute steps**.
- `Cleanup` is its own step; if artifact upload fails, resource cleanup does not depend on upload succeeding.
- `--volumes` here is **strictly for disposable lab databases and isolated projects**.

### 11.1. Limits of `always()`

Never write in operational docs that `if: always()` "guarantees cleanup even if the runner dies." On power loss, forced runner termination, hard workflow timeout, or org-level job blocks, steps may **never run**. You still need external reclamation or ephemeral runners.

In some configs, `always()` can also let long cleanup actions keep running after cancellation up to platform grace limits. In workflows with complex job dependencies, check how `success()`, `failure()`, `cancelled()`, and `always()` interact per CI documentation.

### 11.2. Protecting Log Artifacts

The workflow above illustrates log collection. In real projects, logs can carry PII, tokens, connection strings, or customer-data queries. Before uploading:

- Restrict artifact contents and retention days.
- Prevent logging secrets at source in apps and tests.
- Redact sensitive patterns; do not rely solely on CI secret masking for complex logs.
- Control who can download artifacts and share them in issues/public PRs.
- Omit uploading logs altogether if security policy prohibits it.

Never attach full `docker compose config` to artifacts when Compose interpolates secrets.

## 12. GitLab CI and `after_script` Principles

On a GitLab runner **preconfigured** with Docker Engine and Docker Compose (e.g., a dedicated runner without exposing an unauthenticated public Docker socket):

```yaml
integration:
  stage: test
  variables:
    COMPOSE_PROJECT_NAME: "ci-${CI_JOB_ID}"
  script:
    - docker compose config --quiet
    - docker compose up --abort-on-container-exit --exit-code-from tests
  after_script:
    - docker compose ps -a || true
    - docker compose logs --no-color --timestamps || true
    - docker compose down --volumes --remove-orphans
```

**Notes:**

- `after_script` runs in a separate GitLab Runner phase and should not be assumed to preserve temporary variables or `cd` directory changes from `script`. Hence the project name is set **at the job level**, not only via `export` inside `script`.
- `after_script` behavior on **cancellation** depends on GitLab/runner version, job state, and timeout limits; if the runner is hard-killed or the host dies, it may still not execute.
- `after_script`'s exit status and failed cleanup do not automatically alter the job exit code as you might assume. If cleanup failures must fail jobs, check GitLab rules and add explicit checks or monitoring.
- This example does not set up Docker-in-Docker or expose a Docker daemon over unencrypted TCP; Docker permissions must follow organizational runner security policy.

Like GitHub Actions, treat `after_script` as an **additional cleanup layer**, not a guarantee when the runner ceases functioning.

## 13. Do Not Let Job A's Cleanup Break Job B

### 13.1. Anti-Pattern: Static Project Name

Two concurrent jobs:

```text
Job A: COMPOSE_PROJECT_NAME=integration
Job B: COMPOSE_PROJECT_NAME=integration

Job A: docker compose up -d
Job B: docker compose up -d
Job A: docker compose down --volumes
Job B: test suddenly fails: database disconnected / volume removed
```

Docker Compose treats both jobs sharing `integration` as **one resource group**, even across separate pipelines. The failure is hard to reproduce: each job passes alone, yet collides concurrently.

### 13.2. Preventing Cross-Job Interference

| Risk | Safeguard |
|---|---|
| Same project name | Job-unique `COMPOSE_PROJECT_NAME` |
| Same host port | Omit port publishing if unneeded; allocate dynamic ports or isolated runners |
| Fixed `container_name` | Omit `container_name` unless strictly required |
| Volume `name: shared_data` | Use project-scoped volumes or external volumes with explicit ownership |
| Shared bind `/tmp/test-data` | Use per-job directories or keep test containers on named volumes only |
| Shared Docker socket on runner | Restrict permissions/trust; use ephemeral runners for untrusted workloads |
| Shared external DB | Create per-job databases/schemas/users and DB-level cleanup beyond Compose `down` |
| Two jobs building/pushing one image tag | Tag/digest by commit/build ID; avoid arbitrary overwrites |

**Project isolation** is just one layer. If a service uses a shared cloud database, Compose cleanup **never deletes test rows inside that cloud database**. Roll back or tear down via that system's own APIs or dedicated jobs.

### 13.3. `--remove-orphans` Does Not Mean "Delete Every Docker Container"

Orphans here are Compose containers tagged with the **selected project** whose service is absent from the current Compose model. Never reuse another team's project name assuming `--remove-orphans` deletes only containers this job created.

Conversely, Docker containers created manually without matching project labels **are not cleaned up** by `down --remove-orphans`. If tests spawn extra containers via raw Docker commands, track and clean them up separately by job ownership labels.

## 14. Test Data, Volumes, and Limits of `down --volumes`

### 14.1. When Is `down --volumes` Appropriate?

**Appropriate** when:

- The project/runner is an **ephemeral test environment** with a unique project name.
- Compose-created named volumes contain **disposable** test data only.
- No external or bind-mounted resources are shared with other apps.
- Every test run must start from clean state without depending on a prior job's database.

**Inappropriate** when:

- Operating PostgreSQL, brokers, or volumes holding data worth keeping.
- Jobs share external volumes or networks.
- Post-failure forensic data must be preserved before taking snapshots/backups.
- You are unsure which Docker context or Compose project is currently targeted.

When keeping a failed test database briefly for debugging in an isolated environment, **omit `--volumes` immediately** and use managed TTL/manual cleanup with strict retention, access control, and cost limits.

### 14.2. Does One `down` Clean Up Every Resource?

No. Different resources have different lifecycles:

- **Compose containers/networks**: mostly handled by project-scoped `down`.
- **Named/anonymous volumes**: require `--volumes` where deletion is permitted.
- **External volumes/networks**: Compose does not own them; require separate procedures.
- **Bind-mounted host directories**: `down` leaves host sources intact; written host data persists.
- **Images/build cache**: `down` does not prune all of them; avoid global `prune` on shared runners.
- **Cloud resources**: API-created databases/queues/buckets have no automatic link to Compose cleanup.
- **Test artifacts**: runner artifact folders have their own retention policies.

Thus "the job ran `down`" is only **part** of cleanup. Design teardown for every resource actually provisioned.

### 14.3. Do Not Clean Up the Wrong Project When Directories/Files Change

In CI, runs may use multiple files `-f compose.yaml -f compose.ci.yaml` or subdirectories. If the cleanup step runs from a different path, Compose can load a **different model** or project name and miss the resources.

Prevention:

```bash
docker compose -f compose.yaml -f compose.ci.yaml -p ci-123 up -d
docker compose -f compose.yaml -f compose.ci.yaml -p ci-123 down
```

This illustrates **CLI argument consistency**; `compose.ci.yaml` is not part of the lab. In real pipelines, store file paths and project names in job/env config rather than letting each step re-derive them.

## 15. Cleanup When Runners Vanish: Janitors, TTLs, and Ownership Evidence

### 15.1. Why Is a Janitor Needed?

If a job is killed abruptly, it can leave behind:

- Running containers consuming CPU/RAM.
- Networks and volumes holding test data.
- Occupied host ports.
- Data in bind sources or caches.

On **ephemeral runners**, the entire VM is discarded post-job, minimizing accumulation. On **persistent runners**, you need a mechanism to find and delete expired resources **without disrupting active jobs**.

### 15.2. Tagging and Reclamation Strategy

Janitor rules:

1. Inspect only resources carrying labels/prefixes **owned by authorized CI groups**.
2. Store **job ID, owner, timestamp, or TTL** in trustworthy metadata.
3. Query the CI provider to confirm the job **finished/cancelled/is inactive**; never rely solely on "container looks old."
4. Enforce a grace period because CI cancellations/disconnects can lag status updates.
5. Dry-run and list candidates before deleting, writing an audit log.
6. Run with narrow permissions and verify Docker context/host; avoid global `prune`.
7. Before deleting volumes, confirm the volume is job-owned with no other owner.

Read-only inspection example:

```bash
docker ps -a --filter "label=com.docker.compose.project"
docker volume ls --filter "label=com.docker.compose.project"
docker network ls --filter "label=com.docker.compose.project"
```

This is a **listing command**, not an algorithm deciding what is safe to delete. Never pipe all results directly into `docker rm -f`/`docker volume rm`, because Compose labels also exist on real projects.

### 15.3. Never Delete Based Solely on Name Patterns

A name like `ci-2024-old` does not prove a job ended or its data is unwanted. If an engineer is debugging or a retention hold exists, the janitor must respect it.

When encountering leftover resources of unclear ownership, **alert instead of deleting**. Cleanup safety is just as important as reclaiming capacity.

## 16. Collecting Logs and Test Reports Without Leaking Information

### 16.1. Typically Useful Artifacts

| Artifact | Diagnostic value | Risk |
|---|---|---|
| `docker compose ps -a` before cleanup | Reveals exited/restarting/unhealthy containers | Project/service names can leak internal details |
| `docker compose logs --timestamps` | Startup, SQL, healthcheck, timing errors | May contain credentials, tokens, payloads, PII |
| JUnit XML / pytest reports | Exact failing test and stack trace | May embed sensitive fixtures |
| Metrics / health status | Detects timeouts, OOM, restart loops | May contain internal hostnames/IDs |
| Image digest / Compose version manifests | Reproduces execution conditions | Must not include interpolated secrets |

Prefer writing logs to files and uploading via CI artifacts with tight retention and ACLs. Avoid dumping full `docker inspect`, `env`, or `docker compose config --environment` into public logs.

### 16.2. Preserving Test Outcomes When Log Collection Fails

Never write:

```bash
docker compose up --exit-code-from tests
docker compose logs
docker compose down
```

and let the **last command's** exit code stand for the test result. If tests return 23 while `down` succeeds, the pipeline reports green. Instead use:

```bash
set +e
docker compose up --exit-code-from tests
test_rc=$?
docker compose logs --no-color --timestamps
docker compose down
exit "$test_rc"
```

This short snippet shows **saving the exit code**, though it **does not handle signals/cancellation** or distinguish cleanup failures. Use `run-ci.sh` from Section 8 or an independent CI cleanup step in real workflows.

### 16.3. Bounding Log Collection Time

On a job nearing timeout, log collection must not run forever and forfeit cleanup. Cap log volume with `--tail` or a **runner-available** timeout tool; increase retention for permitted failed jobs without sacrificing critical resource teardown.

Example:

```bash
docker compose logs --no-color --timestamps --tail=500
```

For noisy services, cap per-service lines/sizes and collect structured test reports directly from the framework rather than full stdout.

## 17. Troubleshooting: Cleanup Skipped or Incomplete

| Symptom | Common cause | How to check/fix |
|---|---|---|
| Tests fail yet `down` never runs | `set -e` exited before cleanup line | Use `EXIT trap` or `finally` |
| Tests fail yet CI reports success | `\|\| true` masked failure, or cleanup ran last | Save `test_rc` and return it; remove unneeded `continue-on-error` |
| `up -d` exits 0 while `tests` is `exited (23)` | Detached mode did not wait for test completion | Use `--exit-code-from tests` or check test exit separately |
| Cancelled job leaves containers running | Hard-kill, insufficient grace period, or skipped cleanup step | CI cleanup layer, ephemeral runners, janitor |
| Job A loses DB when job B cleans up | Shared project name/volume | Job-unique project name; audit shared resources |
| `down -v` deletes data to keep | Confused test volume with shared data | Delete only job-owned volumes; check mounts/labels first |
| Volume remains after `down` | `--volumes` omitted | For temporary labs: scoped `down --volumes` |
| Images/cache remain after `down` | `down` does not prune build cache/images | Use separate cache retention; avoid global prune |
| `docker compose ps` shows no containers | Cleanup ran with different project name, cwd, or files | Keep `COMPOSE_PROJECT_NAME` and `-f` consistent |
| `--remove-orphans` removes unexpected containers | Multiple workflows shared one Compose project | Never share project names |
| `down` fails: resource in use | Volume/network still attached to another container | Identify owner; never force-delete active data |
| DB healthcheck stays unhealthy | Slow DB init, permissions, or volume error | Read DB logs and probe; do not wipe volume immediately |
| Tests cannot find DB | Used `localhost` inside test container | Connect to service hostname `db` |
| `LAB_FAIL=1` has no effect | Variable did not reach Compose or shell interpolated wrong | Check `environment` and `$$LAB_FAIL` in command |
| Artifact log is empty | Collected after `down` or wrong project | Collect logs before cleanup under same project |
| CI retry still sees previous data | Shared project/volume after failed cleanup | Name project by run/attempt with fresh test volumes |
| GitLab `after_script` cleans wrong project | Temporary `export` in `script` lost in `after_script` | Set project name in job-level `variables` |
| GitHub `always()` skipped after runner crash | Runner had no execution window left | Use ephemeral runners and a janitor |

### 17.1. Resource-Leak Investigation Workflow

```text
CI job ended; suspected leftover resources?
    |
    +-- Which Compose project did the job actually use?
    |      project env/-p, host/context, -f files
    |
    +-- Do resources carry the exact project label?
    |      docker ps / network ls / volume ls --filter label
    |
    +-- Is that job definitely no longer active?
    |      check CI provider, cancel timestamp, grace period
    |
    +-- Are there external/shared volumes, networks, or binds?
    |      if yes: DO NOT delete by default
    |
    +-- Are logs/evidence needed?
    |      collect per data policy before cleanup
    |
    +-- Authorized to clean up?
           |-- Yes --> docker compose -p <project> down ... exact scope
           |-- No  --> alert owner / investigate
```

### 17.2. Actions to Avoid on Shared Runners

- Never run `docker system prune -a --volumes` to clean up a single job.
- Never delete every container whose name contains `test` or `ci`.
- Never run `down -v` with an uncertain project name or unverified external resources.
- Never dump full `docker inspect`, `env`, or credentials into artifacts.
- Never share `COMPOSE_PROJECT_NAME` across concurrent pipelines.
- Never claim cancelled jobs always execute `trap`/`finally`/`after_script`.
- Never assume an `exited` container vanishes on its own: containers, networks, and volumes have separate lifecycles.

## 18. Safe Compose Pipeline Handoff Checklist

- [ ] I identified the exact **resource scope** for each CI job and Docker context/runner.
- [ ] Every job/matrix shard uses a unique Compose project name consistent across all steps.
- [ ] No `container_name`, host port, bind path, or fixed named volume causes unintended collisions.
- [ ] Finite test services set `restart: "no"` and return accurate exit codes (no error swallowing).
- [ ] CI captures the real test exit code via `--exit-code-from tests`, `run --rm`, or equivalent.
- [ ] A successful `up -d` is never treated as proof integration tests passed.
- [ ] An `EXIT trap`/`finally` or CI cleanup step runs when tests fail.
- [ ] Signal handlers are tested on target runners without promising resilience to `SIGKILL`/host crashes.
- [ ] Logs, container states, and reports are collected **before** deleting containers.
- [ ] Secrets/PII are redacted; artifacts have controlled access, retention, and policy compliance.
- [ ] Test exit codes are preserved; cleanup failures on passing tests surface clearly.
- [ ] `down --volumes` targets only job-owned **disposable test volumes**.
- [ ] `--remove-orphans` runs only when the project name belongs exclusively to the job.
- [ ] Global `prune` is never run on multi-team Docker Engines.
- [ ] Pipeline timeouts leave budget for cleanup, logs, and graceful stops.
- [ ] Fallbacks handle hard-killed runners: ephemeral runners or ownership-verified TTL janitors.
- [ ] Both `LAB_FAIL=0` and `LAB_FAIL=1` were tested, confirming zero leftover project resources.
- [ ] Cancelled/timed-out jobs have a dedicated leftover-resource check procedure.
- [ ] Databases/brokers used in tests have verified named-volume, backup/retention, and real-data safeguards.
- [ ] Out-of-Compose resources (cloud DBs, test buckets, ephemeral accounts) have independent teardown.

**Self-Check Questions**

1. Why can `set -e` stop `docker compose down` at the end of a script from running when tests fail?
2. If tests return 23 while `down` returns 0, which exit code must the script return so CI does not falsely go green?
3. How does `docker compose up -d` differ from `up --exit-code-from tests` regarding test outcomes?
4. Why does each matrix job need its own `COMPOSE_PROJECT_NAME`?
5. Which resources does `--remove-orphans` target, and when can it be dangerous?
6. How do `down` and `down --volumes` differ on named volumes?
7. Why shouldn't `docker system prune -a --volumes` be used on shared runners?
8. When tests fail, should `docker compose logs` run before or after `down`?
9. Does `trap ... EXIT` execute when Linux sends `SIGKILL`? Why or why not?
10. Does `if: always()` in GitHub Actions guarantee cleanup if a runner loses power?
11. Why should GitLab's `after_script` read the project name from job-level `variables` rather than a temporary `export` in `script`?
12. If a CI job left behind a volume with no remaining container, how do you verify ownership before deleting it?
13. Why does `docker compose run --rm tests` not replace database/network cleanup?
14. In the lab, why must `$$LAB_FAIL` appear in `compose.yaml`'s `command`?
15. If a workflow's tests passed yet cleanup failed, should the job pass or fail? Which factors decide that policy?

## Official References

- [Docker Compose CLI — up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Compose CLI — down](https://docs.docker.com/reference/cli/docker/compose/down/)
- [Docker Compose CLI — run](https://docs.docker.com/reference/cli/docker/compose/run/)
- [Docker Compose CLI — ps](https://docs.docker.com/reference/cli/docker/compose/ps/)
- [Docker Compose CLI — logs](https://docs.docker.com/reference/cli/docker/compose/logs/)
- [Docker Compose — Project name](https://docs.docker.com/compose/how-tos/project-name/)
- [Docker Compose — Startup order and healthchecks](https://docs.docker.com/compose/how-tos/startup-order/)
- [Compose file reference — services](https://docs.docker.com/reference/compose-file/services/)
- [Docker Engine — Resource labels](https://docs.docker.com/engine/manage-resources/labels/)
- [Docker Engine — Prune unused objects](https://docs.docker.com/engine/manage-resources/pruning/)
- [Bash manual — Traps](https://www.gnu.org/software/bash/manual/html_node/Signals.html)
- [GitHub Actions — Workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)
- [GitHub Actions — Status check functions: always](https://docs.github.com/en/actions/reference/workflows-and-actions/expressions#always)
- [GitHub Actions — Workflow cancellation](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/cancel-a-workflow-run)
- [GitLab CI — after_script](https://docs.gitlab.com/ci/yaml/#after_script)
- [GitLab Runner — Executor and job lifecycle](https://docs.gitlab.com/runner/executors/)

**Takeaway:** A reliable Compose pipeline must **preserve test results**, **collect logs before teardown**, **delete only job-owned resources**, and **account for killed runners**. `EXIT trap`, `finally`, `if: always()`, and `after_script` cover ordinary failures and soft cancellations, yet are **no absolute guarantee when hosts or runners die**. Always assign unique Compose project names per job, reserve `down --volumes` for disposable test data, and run controlled orphan reclamation.
