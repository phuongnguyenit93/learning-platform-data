# Tracking Container Completion with `wait` and Distinguishing It from Readiness Waiting

## 1. Two Different Questions in the Container Lifecycle

When operating multi-container applications with **Docker Compose**, the same word “wait” can mean two very different things:

- **“When is a service ready to receive requests?”** For example, Nginx must return HTTP responses successfully or PostgreSQL must accept connections before tests begin. This is a **readiness** problem, typically handled using `healthcheck`, `depends_on: condition: service_healthy`, and `docker compose up --wait`.
- **“When does a task inside a container finish?”** For example, a service running migrations, data imports, or integration tests must finish before the pipeline moves on. This is a **completion** problem, and `docker compose wait` **blocks further execution until the container stops**.

These two states are not equivalent. A web server can already be **healthy** yet keep running for days; waiting for it to **finish** usually makes no sense. Conversely, a test job can finish with a **non-zero exit code**; the container having stopped does not mean the test succeeded.

This lesson belongs to the **CLI and Lifecycle** chapter of the **DEVOPS_DOCKER_COMPOSE** module. After this lesson, you will be able to:

1. Use `docker compose wait [SERVICE...]` to watch one or more services **finish**.
2. Use `docker compose up -d --wait` to wait for services to reach **running/healthy** before running the next step.
3. Inspect the **main process exit code** inside a container properly without confusing it with **healthcheck status**.
4. Build reproducible development or integration-testing flows: start dependencies, wait for readiness, run jobs, capture results, save logs, and clean up the right project.
5. Spot common traps when waiting on long-running services, when jobs auto-restart, when containers go unhealthy, or when configs include secrets and persistent data.

> **Scope:** Examples use Docker Compose V2 (`docker compose`) syntax on a single Docker Engine. Work inside a dedicated lab project. Do not run volume-deletion commands on stacks holding data you must preserve.

## 2. Lifecycle Diagram: “Running”, “Healthy”, and “Finished”

Imagine a project with two services:

- `web`: Nginx acting as an HTTP server, expected to **keep running**.
- `job`: A program calling `web`, performing a short task, and **exiting**.

```mermaid
flowchart TD
    A["Create and start container"] --> B["Main process running"]
    B --> C{"Has healthcheck?"}
    C -->|Yes| D["starting → healthy or unhealthy"]
    C -->|No| E["running; no healthy signal"]
    D --> F["Service keeps running"]
    E --> F
    F --> G["Main process exits"]
    G --> H["Container stopped/exited<br/>records exit code"]
    W["up --wait"] -.->|"Waits for running/healthy"| D
    X["compose wait"] -.->|"Waits for container stop"| H
```

The diagram is a conceptual model: if the main process exits before the healthcheck completes, the container can transition directly to `exited`; a healthcheck is not mandatory for every container.

| Observation | Meaning | What Can You Conclude? |
| --- | --- | --- |
| Container `running` | Main process is still running | Not sufficient to confirm the application is ready to serve |
| Health `starting` | Healthcheck has not reached a verdict yet | Cannot conclude readiness yet |
| Health `healthy` | Healthcheck command succeeded per configured policy | Ready **per declared criteria**, not guaranteed every business feature works |
| Health `unhealthy` | Healthcheck failed consecutively enough times | Must investigate cause; main process can still be `running` |
| Container `exited (0)` | Main process finished with exit code 0 | Typically successful completion per program convention |
| Container `exited (N)`, N != 0 | Main process finished with non-zero code | Typically an error; inspect logs and the program's code meaning |

**Keep two axes separate:** `healthy/unhealthy` concerns serving status while the container is running; `ExitCode` concerns the outcome when the main process finishes. A valid job can be `exited (0)` without ever having a `healthy` state, since it does not need a healthcheck.

## 3. `docker compose wait`: Wait for Containers to Stop

Syntax:

```bash
docker compose wait [SERVICE...]
```

Meaning: **Blocks the current terminal until containers of all or the specified services stop**. Supplying service names narrows the watch scope. Omitting service names can include containers across the entire recognized project, which is usually unsuitable for projects with long-running web servers.

Example:

```bash
# Wait for job to finish; specify project name explicitly
docker compose -p wait-lab wait job
```

**Do not infer** merely from `wait` completing that:

- The job succeeded: the container may have stopped with an error code.
- Dependent services are ready: the container may have stopped due to misconfiguration or crashing.
- The stack was cleaned up: `wait` is not a substitute for `down`.

To determine job pass/fail, **inspect the container's exit code**, or use a CI orchestration option that intentionally propagates exit codes such as `docker compose up --exit-code-from <service>` or `docker compose run --rm <service>`. Never build a pipeline relying solely on `wait` returning control.

### What Happens If You Wait on a Long-Running Server?

```bash
# ILLUSTRATION ONLY — do not run while expecting web to stay running continuously
docker compose -p wait-lab wait web
```

While `web` keeps running, that command **keeps waiting**. It does not return when Nginx becomes healthy, nor does it turn a healthcheck into a completion signal. This explains why a deployment workflow can appear “hung forever” when using `compose wait web` instead of `up --wait`.

### Note on `--down-project`

Some Compose V2 versions support:

```bash
docker compose wait --help
```

In which `--down-project` is an option tied to **tearing down the project when containers stop** per CLI version semantics. Do not use this option in the lab because it can stop services you still need for investigation, log collection, or data verification. When cleanup is needed, run `down` deliberately after gathering results. Check `--help` on your actual Compose version instead of assuming every install shares the exact same flags.

## 4. `docker compose up --wait`: Wait for Services to Be Running or Healthy

Common syntax:

```bash
docker compose up -d --wait --wait-timeout 60 web
```

Components:

- `up` creates/runs services per configuration; can recreate containers if config or image changed.
- `-d` runs in detached mode. `--wait` also implies detached mode in supported versions.
- `--wait` waits for started services to reach **running** or **healthy**, depending on whether the service declares a healthcheck.
- `--wait-timeout 60` limits wait time in seconds; if services fail to satisfy the condition in time, the command can fail.

For `web` with an HTTP healthcheck, `up --wait` helps ensure the healthcheck reports healthy before the next step. For a service **without a healthcheck**, reaching `running` **does not prove** it can reach its database, handle requests, or finish initialization.

### Key Comparison Table

| Command | Which Event Does It Wait For? | Fits For | Does Not Automatically Guarantee |
| --- | --- | --- | --- |
| `docker compose wait job` | `job` container **stops** | Finite jobs: migrations, batch, tests | Exit code = 0, other apps ready |
| `docker compose up -d --wait web` | `web` reaches **running/healthy** | Starting servers, databases, supporting infra | Waiting for finite jobs to finish, full business tests |
| `docker compose up -d web` | Sends create/run request and returns prompt | Background startup followed by manual observation | Readiness without extra checks |
| `docker compose restart web` | Restarts current container | Restarting process with existing container config | Applying new YAML, verifying readiness |
| `docker compose up --exit-code-from job` | Runs stack and returns **exit code** of selected service | Pipelines with job/test services | Saving artifacts or preserving right data |
| `docker compose run --rm job` | Runs a one-off container with service command and returns run result | On-demand jobs, simple CI | Cleaning up all project dependencies/volumes |

Both commands contain the word “wait” yet **do not replace each other**. In a complete workflow, you can use `up --wait` for dependent services, followed by `compose wait` for a job.

## 5. Lab: One Web Server Needing Healthy and One Job Needing Completion

This lab clearly demonstrates both flows:

1. Start Nginx and wait for its HTTP healthcheck to reach `healthy`.
2. Start a BusyBox job that calls Nginx, wait for the job to stop, and inspect `ExitCode` and logs.

### 5.1. Preparation

Requires a running Docker Engine, Docker Compose V2, and registry access to pull two images. Create a dedicated **`compose-wait-lab/`** directory and save `compose.yaml` inside:

```yaml
name: compose-wait-lab

services:
  web:
    image: nginx:stable-alpine
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s

  job:
    image: busybox:1.36
    command:
      - sh
      - -c
      - |
        echo "Job started"
        sleep 5
        wget -qO- http://web/ > /dev/null || exit 5
        echo "Job completed"
        exit 0
    depends_on:
      web:
        condition: service_healthy
    restart: "no"
    networks:
      - backend

  failing-job:
    image: busybox:1.36
    profiles: ["failure"]
    command: ["sh", "-c", "echo 'Expected failure'; sleep 2; exit 7"]
    restart: "no"
    networks:
      - backend

networks:
  backend:
```

**Configuration explanation:**

- `web` is a long-lived service running Nginx on **internal port 80**. `wget` inside the Nginx Alpine image checks HTTP locally inside the container. If you change images, verify the healthcheck tool exists.
- `job` is a finite task: prints log, sleeps 5 seconds, sends an HTTP request to `http://web/` via service DNS on the `backend` network, and exits 0 on success or 5 if `web` is unreachable.
- `depends_on: condition: service_healthy` on `job` tells Compose to **wait for `web`'s healthcheck to pass** when bringing up dependent services. This coordinates startup order; if connections break later, the app must still handle errors itself.
- `restart: "no"` prevents auto-restarting `job` after it finishes, making completion checks clear.
- `failing-job` belongs to profile `failure` and does not run during normal `up`. It deliberately returns code 7 to illustrate **stopping does not mean succeeding**.
- No `ports` are declared because `job` talks directly to `web` on the Compose network. Publishing web ports to the host is unnecessary.

To avoid accidentally checking a project in another directory, all commands below pass `-p wait-lab`. This flag takes precedence over top-level `name: compose-wait-lab`.

### 5.2. Step A — Wait for `web` to Be Ready

In the directory containing `compose.yaml`:

```bash
# Validate file before applying
docker compose -p wait-lab config --quiet

# Start only web and wait for running/healthy per configuration
docker compose -p wait-lab up -d --wait --wait-timeout 60 web

# Observe status and logs
docker compose -p wait-lab ps -a
docker compose -p wait-lab logs --tail=30 web
```

**Expected outcome:** `web` shows state `running` and health `healthy`. `job` was not asked to start in this step. `up --wait` returns control once readiness criteria are met; **Nginx keeps running**.

If `up --wait` errors or times out, inspect `ps -a`, `logs web`, and the healthcheck before continuing. Do not treat reaching the next shell line as proof `web` is healthy if `up` failed.

### 5.3. Step B — Start `job` and Wait for It to Finish

```bash
# Start job in background; dependent web is already running
docker compose -p wait-lab up -d job

# Wait for the job service's container to stop
docker compose -p wait-lab wait job

# View stopped container and job logs
docker compose -p wait-lab ps -a job
docker compose -p wait-lab logs --tail=30 job
```

Depending on machine speed and how fast you type commands, `job` may already finish **before** `wait` is called; checking an already-stopped container finishes quickly. In this run, `wait` **does not wait for `web` to stop**, because you specified service `job`.

Expected outcomes:

- `job` logs contain `Job started` and `Job completed`.
- Container `job` exits with exit code **0** if the request to Nginx succeeded.
- `web` stays running and healthy after `job` stops.

Cross-check after waiting:

```bash
docker compose -p wait-lab ps -a
docker compose -p wait-lab logs --tail=30 web
```

| Service | Before Waiting for `job` | After `wait job` | Explanation |
| --- | --- | --- | --- |
| `web` | `running (healthy)` | Usually still `running (healthy)` | Long-lived server is not stopped by `wait job` |
| `job` | `running` or already `exited` | `exited (0)` on a successful run | Job is finite work |
| Command `wait job` | Waiting if job still runs | Returns control when job stops | Synchronizes on **completion**, not HTTP readiness |

### 5.4. Step C — Inspect Exit Code from Docker Engine

`docker compose ps -a` shows finished container info. To inspect accurately with tooling, grab the container ID by **service and project**, then use `docker inspect`.

On **bash/zsh**:

```bash
cid="$(docker compose -p wait-lab ps -a -q job)"
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' "$cid"
```

On **Windows PowerShell**:

```powershell
$jobContainerId = docker compose -p wait-lab ps -a -q job
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' $jobContainerId
```

For a succeeding job, expected output contains `exited 0`. `.State.Status` and `.State.ExitCode` are Docker container state properties, distinct from healthcheck status.

If no container ID is returned, check whether you are using the right project, Compose file, and Docker context; the service may not have been created, or a one-off container may have been removed by `run --rm`.

**Note on exit codes:** Here we read `.State.ExitCode` of **the `job` container** to determine the outcome. Do not blindly treat `docker compose wait`'s own exit code as the test result without verifying your CLI/version behavior. For passing test outcomes into pipelines, Section 8 introduces commands that return service exit codes explicitly.

## 6. Failure Experiment: Container Stops with a Non-Zero Exit Code

To see that completion does not equal success, run `failing-job` declared under profile `failure`:

```bash
docker compose -p wait-lab --profile failure up -d failing-job
docker compose -p wait-lab --profile failure wait failing-job
docker compose -p wait-lab --profile failure ps -a failing-job
docker compose -p wait-lab --profile failure logs failing-job
```

This service waits 2 seconds and runs `exit 7`. Expected results:

- `wait failing-job` completes once the container stops.
- `ps -a` shows `failing-job` has exited.
- `docker inspect` shows `ExitCode` is **7**, meaning the task failed with the code intentionally produced by the example.

Check exit code in bash/zsh:

```bash
cid="$(docker compose -p wait-lab --profile failure ps -a -q failing-job)"
docker inspect --format '{{.State.ExitCode}}' "$cid"
```

Key takeaway: if you wrote “`docker compose wait failing-job` finished, so test PASS”, you would falsely report success. Proper workflows must **wait for stop and classify the result**; those two steps can be handled by separate commands.

## 7. Healthchecks and Dependencies: Why “Ready” Is Harder Than “Running”

### 7.1. A Healthcheck Measures One Specific Criterion

For `web` in the lab:

```yaml
healthcheck:
  test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/"]
  interval: 5s
  timeout: 3s
  retries: 5
  start_period: 5s
```

Docker periodically runs the command inside the container:

- Command returns **0** → check counts as passing.
- Command fails repeatedly per `retries` and timing rules → can become `unhealthy`.
- `start_period` gives a grace window when the service starts; failures during this window do not count the same as during steady state.

A `healthy` healthcheck **does not mean** database migrations finished, users can log in, or every HTTP route works. For real services, design readiness endpoints that reflect essential conditions before receiving traffic or running tests.

### 7.2. `depends_on` Waits for the Right Service

In the lab:

```yaml
job:
  depends_on:
    web:
      condition: service_healthy
```

The `web` reference is a **service name**, not a container ID or hostname. When bringing up `job` with dependencies, Compose waits for `web`'s healthcheck to satisfy the declared condition. Once `job` starts, `depends_on` **does not handle HTTP errors while `job` is running**. That is why `job`'s command still handles failed `wget` with `exit 5`.

If the dependent service is PostgreSQL, `pg_isready` usually only checks whether the database accepts connections; migrations, data seeding, and schemas require separate steps. For Redis, `redis-cli ping` shows basic responsiveness without guaranteeing application business logic.

### 7.3. Why Not Use `up --wait` to Wait for a Job to Finish?

Suppose a job takes just a few seconds:

```bash
# Do not use as a guarantee that the job has finished
docker compose -p wait-lab up -d --wait job
```

`up --wait` primarily waits for services to be **running/healthy**. A finite job can be `running` when the command returns control, yet **not finished**. If the job exits too fast before the wait condition settles, the command can error instead of confirming job success. Hence it does not replace `wait job` or exit-code checks.

Conversely, `docker compose wait web` can block indefinitely while Nginx runs stably; it does not tell you when `web` is ready.

## 8. Using the Right Tool in CI/CD and Integration Testing

In pipelines, beyond confirming a container stopped, the most important requirement is **propagating pass/fail outcomes to the CI system**. There are at least two common patterns, depending on whether you orchestrate the whole stack or run an individual job.

### 8.1. Run the Whole Stack with `--exit-code-from`

On a fresh CI project, avoiding name collisions with any active lab project:

```bash
docker compose -p wait-ci-001 \
  up --abort-on-container-exit --exit-code-from job
```

Characteristics:

- `up` runs in attached mode to track stack containers.
- `--exit-code-from job` designates using **service `job`'s container exit code** as `up`'s return code; this option also triggers stopping when a container exits.
- `--abort-on-container-exit` stops remaining stack containers when any container exits. In a long-lived `web` + short-lived `job` setup, typically `job` exits and Compose stops `web`.
- Since `job` has `depends_on: service_healthy`, Compose waits for `web` to become healthy before creating/running `job` per condition.

After the command, save logs or reports before cleaning up:

```bash
docker compose -p wait-ci-001 ps -a
docker compose -p wait-ci-001 logs --no-color --timestamps job
docker compose -p wait-ci-001 down
```

**In real CI:** The cleanup step must run **even if tests fail**, while the test step's exit code must be preserved as the job result. Many CI platforms provide `finally`, `always()`, or equivalent post-steps. If a shell pipeline is set to exit immediately on error, wrap cleanup in a guaranteed teardown hook and do not let `down`'s exit code overwrite the test outcome.

Note that if another container **crashes before `job`**, `--abort-on-container-exit` can also stop the stack. Test designs must monitor dependencies and evaluate outcomes accurately, not merely check whether `job` was created. When multiple services must complete independently, structure them as explicit steps/jobs.

### 8.2. Run a One-Off Task with `run --rm`

When CI should run one `job` container and directly receive the task's exit code:

```bash
docker compose -p wait-ci-run-001 run --rm job
```

`run` creates a one-off container from `job`'s service declaration. By default, Compose can start declared dependent services if not running yet (unless skipped); `--rm` deletes **the one-off container** upon exit, not volumes or the whole project.

Advantage: the CLI returns the job run's result directly, suiting short tests or migrations. However, if you already ran `up -d job` and then run `run --rm job`, you will execute **the job a second time** in a new container. Pick one execution strategy to avoid running imports/migrations twice.

After saving results, clean up the specific CI project:

```bash
docker compose -p wait-ci-run-001 down
```

If a pipeline requires a **fresh database each run**, assign a unique project name per job and manage test volumes separately. Only run `down --volumes` once certain the volumes hold disposable test data and needed artifacts were saved. Never apply test data-wipe rules to live server stacks.

### 8.3. Quick Choice by Goal

| Need | Suggested Action | Why? |
| --- | --- | --- |
| Dev wants `web` and DB ready before hitting APIs | `up -d --wait` + healthcheck | Waits for serving conditions |
| Script needs to know batch import finished | `up -d import` → `wait import` → check `ExitCode` | Tracks completion then classifies outcome |
| CI wants test job exit code directly | `up --exit-code-from test` or `run --rm test` | Passes pass/fail directly into pipeline |
| Monitoring continuous services | Healthcheck + logs + monitoring/alerts | `wait` only signals stopping; misses live quality errors |
| Stop stack after obtaining test results | Collect logs/artifacts → `down` on right project | Prevents premature cleanup or data loss |

## 9. Common Errors and Resolutions

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `docker compose wait web` waits forever | `web` is a long-running server that has not stopped | Use `up --wait` to wait for readiness; use healthchecks/monitoring for long-lived services |
| `up --wait` finishes yet API still errors | Missing healthcheck or healthcheck too shallow | Define real readiness, test end-to-end requests, and handle dependencies |
| `up --wait` times out even though container is `running` | Healthcheck failed or did not pass before timeout | Inspect `ps -a`, `logs`, healthcheck, timeout/start_period |
| `wait job` completes even though job failed | Job stopped with non-zero exit code | Use `ps -a`/`docker inspect` and logs; pass actual exit code to CI |
| Job never stops | Job runs infinite loop, process won't exit, or restart policy | Check command/entrypoint, logs, and `restart`; enforce job/pipeline timeouts |
| `wait` watches the wrong stack | Different `-p`, `-f` files, or Docker context than `up` | Use identical project, config files, and Engine |
| `wait job` reports no container to watch | Service never created or container already removed by `run --rm` | Start properly via `up`, or capture result directly from `run` |
| Health `unhealthy` while process stays running | Healthcheck and running status are separate mechanisms | Test healthcheck command directly inside the image and check dependencies |
| CI reports PASS when test failed | Only waited for completion, skipped exit code check, or cleanup masked failure | Use `--exit-code-from`/`run --rm`; save exit code before cleanup |
| Job reruns repeatedly after finishing | `restart: always`, `unless-stopped`, or external retry loop | Finite jobs need appropriate restart policies and controlled retries |
| Test report vanishes after cleanup | Artifact stayed inside removed container/volume | Export or save artifacts before `down`; define explicit volume/backup policies |

### Useful Diagnostic Command Set

```bash
# Confirm effective Compose model
docker compose -p wait-lab config

# Show stopped containers as well
docker compose -p wait-lab ps -a

# Logs for relevant services
docker compose -p wait-lab logs --tail=100 web
docker compose -p wait-lab logs --tail=100 job

# Get stopped job container ID
docker compose -p wait-lab ps -a -q job

# Check CLI version and supported flags
docker compose version
docker compose wait --help
docker compose up --help
```

`config` and `logs` can expose sensitive data if apps print secrets or configs interpolate credentials. Never publish outputs containing passwords, tokens, or internal details. For service-to-service connections, use service DNS names on the Compose network; publish host ports only when genuinely needed.

## 10. Practice Distinguishing Completion vs. Readiness

### Question 1. Web service is healthy yet command never returns

A developer runs `docker compose wait web`. Nginx is healthy and serving requests, yet the terminal keeps waiting. What is the cause and the better command?

**Suggested answer:** `wait` waits for **the container to stop**, so this behavior is expected for a long-running server. If the goal is waiting for `web` to be ready, use `docker compose up -d --wait web` with a healthcheck reflecting readiness.

### Question 2. Finished job guarantees success?

A migration job finishes and `docker compose wait migrate` returns control. `docker inspect` shows `.State.ExitCode = 42`. Should the pipeline report success?

**Suggested answer:** No. `wait` only synchronizes on **completion**; code 42 is non-zero, typically indicating an error by program convention. Inspect logs and feed the actual exit code to the pipeline. You can use `--exit-code-from migrate` or `run --rm migrate` in an appropriate workflow.

### Question 3. How does `running` differ from `healthy`?

A PostgreSQL container is `running`, yet the application cannot connect; the `pg_isready` healthcheck is still failing. Should integration tests start merely because the container is running?

**Suggested answer:** Not yet. `running` only indicates the process is active. Use healthchecks and `depends_on: condition: service_healthy`, or `up --wait`, to coordinate readiness; afterward also ensure migrations/fixtures are ready and code handles disconnects.

### Question 4. Why doesn't `up --wait job` replace `wait job`?

A data-processing job takes 40 seconds and has no healthcheck. `up --wait job` returns after the job has only run for a few seconds. Can the job be considered complete?

**Suggested answer:** No. `up --wait` only checks for `running/healthy`; the job is still running. You must watch until the container stops and inspect its exit code.

### Question 5. Running multiple CI jobs on the same Engine

CI jobs A and B both have `web + test` services, depend on a database, and use named volumes. How do you prevent interference and preserve results?

**Suggested answer:** Give each CI run a unique project name via `-p`; avoid colliding host ports, `container_name`, and external volumes; wait for dependencies to be healthy, run tests and propagate exit codes; collect logs/artifacts before cleanup; only remove temporary test volumes belonging to that project.

### Question 6. Is adding `--down-project` helpful or harmful?

A team wants to keep Nginx alive to inspect a failing job, yet plans to run `docker compose wait --down-project`. Should they use it?

**Suggested answer:** Unsuitable for investigation because tearing down the project can stop Nginx and remove resources needed for debugging. Wait for the job to finish, capture status, exit code, and logs; then explicitly run `down` on the right project once done.

## 11. Practical Application Checklist

- [ ] I distinguish **waiting for readiness** from **waiting for completion**.
- [ ] For long-running servers, I use proper healthchecks and `up --wait` when needed.
- [ ] For finite jobs, I use `wait <service>` or one-off mechanisms and inspect exit codes.
- [ ] I do not treat `wait` finishing as proof that tests passed.
- [ ] I do not treat `running` as proof that all endpoints are ready.
- [ ] I understand `depends_on: condition: service_healthy` only coordinates startup conditions and does not replace application retries.
- [ ] Pipelines preserve test exit codes across log collection and cleanup steps.
- [ ] I keep project names, Compose files, and Docker contexts consistent across `up`, `wait`, `ps`, `logs`, and `down`.
- [ ] I do not accidentally set restart policies that cause finite jobs to loop endlessly.
- [ ] I protect secrets, test reports, and volumes containing data that must be kept before deleting a project.

**Takeaway:** `docker compose wait` is a tool to **wait for containers to stop**; `docker compose up --wait` is a tool to **wait for services to be running or healthy**. To decide whether a task **succeeded**, read its **exit code** or use an orchestration command that propagates exit codes appropriately. Clearly distinguishing these three conditions—*running*, *ready*, and *completed successfully*—makes development stacks, integration testing, and single-host deployments far more reliable.
