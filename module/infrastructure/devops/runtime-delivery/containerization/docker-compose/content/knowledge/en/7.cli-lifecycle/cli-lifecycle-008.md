# Managing Exit Codes of Processes, Services, and Docker Compose Commands

## Learning Objectives

In a Docker Compose stack, a command succeeding does not necessarily mean **every application is functioning properly**. For instance, `docker compose up -d` can return exit code `0` because Compose successfully asked Docker to create and start containers, yet seconds later a process inside a container exits with code `23`. Conversely, a migration job exiting with `0` is completely normal even though `docker compose ps -a` shows `Exited (0)`.

This lesson belongs to the **CLI and Lifecycle** chapter, focusing on reading and managing **exit codes** in Docker Compose when standing up multi-container applications, running one-off jobs, handling dependencies, integration testing, and cleaning up afterward.

After this lesson, you will be able to:

- Distinguish the exit code of the **main process**, the state of a **container/service**, and the exit code of the **`docker compose ...` command** received by the shell.
- Inspect exit codes via `docker compose run`, `exec`, `ps -a`, and `docker inspect`, while reading `logs` to pinpoint root causes.
- Accurately interpret results of `up -d`, `up --wait`, `up --exit-code-from`, `--abort-on-container-exit`, and `--abort-on-container-failure`.
- Propagate integration test/migration outcomes back to CI without accidentally masking failure codes.
- Recognize how healthchecks, stop signals, service dependencies, secrets, and persistent data affect determining whether a stack truly succeeded.

> Examples use Docker Compose v2 (`docker compose`), a running Docker Engine, and ability to pull public images. Commands execute inside the directory containing `compose.yaml`. Exit codes have no universal business meaning across all programs: only codes **defined** by a program or tool can be interpreted accurately.

## 1. Three Result Layers to Distinguish

### 1.1. Process Exit Code

When the main process inside a container finishes, it yields an **exit code**. By common Unix/Linux convention:

- `0` typically means the program reports completing successfully.
- A **non-zero** code usually signals an error or a program-specific exit condition. For instance, a script deliberately runs `exit 23` to denote a failed test case.
- For processes terminated by signals, shells or tools may represent codes as `128 + signal number`; for example, `137` often relates to SIGKILL and `143` to SIGTERM. This is an **investigative clue**, not sufficient proof of the real cause; notably, `137` does not by itself prove out-of-memory (OOM).

This code belongs to **the process that ran**. A short job may intentionally exit `0`; a long-running web server normally should not exit while serving.

### 1.2. Container/Service State

Docker Engine tracks containers in states like `created`, `running`, and `exited`. `docker compose ps -a` displays the status of **containers belonging to the project**, potentially including `Exited (code)` and healthcheck info.

A **service** in Compose is a declaration for creating and managing containers by role (such as `web`, `db`, `worker`). A service **has no single fixed aggregate exit code** if multiple replicas exist or containers were recreated. To investigate exit codes, identify the exact **container instance** and corresponding run.

`running` does not prove application readiness; `healthy` only proves the **declared healthcheck** passed, not end-to-end transactions across all dependencies.

### 1.3. Compose CLI Command Exit Code

Each invocation of `docker compose ...` is a **command on the host** with its own exit code. Depending on the subcommand, this code may reflect:

- Whether parsing the config or calling Docker Engine succeeded or failed.
- The return code of a command inside a container (`run` or `exec` when that command actually executed).
- The exit code of the selected service in `up --exit-code-from SERVICE` mode.

Do not assume every Compose command automatically collects every container's exit code and returns it to the shell.

~~~mermaid
flowchart TD
    Host["Shell or CI invokes<br/>docker compose ..."] --> CLI["Compose CLI command<br/>has its own exit code"]
    CLI --> Engine["Docker Engine manages containers"]
    Engine --> C1["Container web<br/>process still running"]
    Engine --> C2["Container job<br/>process exits 23"]
    C1 --> H["Healthcheck / real request"]
    C2 --> I["docker inspect / ps -a<br/>shows exit 23"]
    CLI --> R["Shell receives exit code<br/>depending on subcommand and flags"]
~~~

**Easy-to-remember example:** `docker compose ps` can return `0` because querying state succeeded, **even when** a container in the table shows `Exited (23)`. There is no contradiction here.

## 2. Preparing a Stack to Observe Exit Code Types

Create a lab directory containing a `compose.yaml` file as follows:

~~~yaml
name: exit-code-lab

services:
  web:
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
    networks:
      - appnet
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1/"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s

  job-ok:
    image: alpine:3.20
    profiles: ["jobs"]
    command: ["/bin/sh", "-c", "echo 'job-ok complete'; exit 0"]

  job-fail:
    image: alpine:3.20
    profiles: ["jobs"]
    command: ["/bin/sh", "-c", "echo 'job-fail: simulated error' >&2; exit 23"]

  smoke-test:
    image: alpine:3.20
    profiles: ["tests"]
    networks:
      - appnet
    depends_on:
      web:
        condition: service_healthy
    command:
      - /bin/sh
      - -ec
      - |
        echo "Checking HTTP inside Compose network"
        wget -q -O /dev/null http://web:80/
        echo "Smoke test PASS"

networks:
  appnet:
~~~

**Purpose of each service:**

| Service | Process Type | Expected Outcome |
|---|---|---|
| `web` | Long-running Nginx; has HTTP healthcheck | Remains `running` and can reach `healthy`. |
| `job-ok` | One-off command, deliberately `exit 0` | Container exits successfully. |
| `job-fail` | One-off command, deliberately `exit 23` | Container exits with code `23`, simulating a failing task. |
| `smoke-test` | Accesses `web` via internal DNS and exits | Succeeds when HTTP request to Nginx returns OK; fails when `wget` fails. |

Both `job-*` services belong to profile `jobs`; `smoke-test` belongs to profile `tests`. Thus `docker compose up -d` starts only `web` by default. When needed, we invoke each job directly or enable profiles in test checks.

**Other characteristics:** `web` publishes a port to the host, while `smoke-test` uses the `appnet` network to reach `http://web:80/`. No extra port publishing is needed for smoke-test. This file needs no secrets or volumes since it illustrates lifecycle; when adding databases and persistent data, all exit-code rules remain the same.

Validate configuration before running:

~~~bash
docker compose config -q
docker compose config --services
~~~

`config -q` returns `0` if Compose accepts the config, yet **does not create containers, does not try pulling images, and does not guarantee the application will run**.

## 3. `docker compose run`: Capturing Short Job Exit Codes

`docker compose run SERVICE` creates a **one-off container** using the service's configuration, suitable for migrations, data seeding, tests, batch jobs, or CLI checks.

Test the succeeding service:

~~~bash
docker compose run --rm -T job-ok
~~~

Expected output:

~~~text
job-ok complete
~~~

Test the failing service:

~~~bash
docker compose run --rm -T job-fail
~~~

Expected output:

~~~text
job-fail: simulated error
~~~

The second command normally returns **exit code 23**, the code of the program executed inside the container. `--rm` deletes the container after exit; `-T` disables pseudo-TTY allocation, fitting non-interactive scripts/CI.

### 3.1. Reading Exit Codes Immediately in Bash

~~~bash
docker compose run --rm -T job-fail
job_code=$?
printf 'job exit code = %s\n' "$job_code"

if [ "$job_code" -ne 0 ]; then
  echo "Job failed"
fi
~~~

In Bash, `$?` holds the status of **the most recently completed command**. Save it immediately before calling `echo`, `printf`, or any other command because they overwrite `$?`.

### 3.2. Reading Exit Codes in Windows PowerShell

~~~powershell
docker compose run --rm -T job-fail
$jobCode = $LASTEXITCODE
Write-Host "job exit code = $jobCode"

if ($jobCode -ne 0) {
    Write-Host "Job failed"
}
~~~

For native programs like `docker.exe`, `$LASTEXITCODE` holds the program's exit code. PowerShell's `$?` variable indicates success/failure by PowerShell rules and **is not** the numeric exit code to capture in this example.

> If Compose cannot create the container (e.g., Docker Engine not running, missing image, invalid config), `run` still fails, yet the exit code may be Compose/Docker's own error code **rather than** the job's emitted code. Read stderr and logs to tell them apart.

### 3.3. Keeping Containers for Post-Exit Investigation

Omit `--rm`:

~~~bash
docker compose run -T job-fail
docker compose ps -a
~~~

The one-off container remains in `Exited (23)` state for inspection unless other cleanup policies or commands remove it. Grab the generated container name/ID from `docker compose ps -a` or `docker ps -a`, then run:

~~~bash
docker inspect <CONTAINER_ID> --format '{{.State.ExitCode}}'
docker inspect <CONTAINER_ID> --format '{{.State.OOMKilled}}'
~~~

Be sure to **replace `<CONTAINER_ID>` with the actual ID** when running; it is a documentation placeholder, not literal shell syntax. `State.ExitCode` is the exit code Docker recorded for **that container**; `State.OOMKilled` checks whether cgroup/Docker recorded an OOM kill.

When finished testing, clean up stopped one-off containers with `docker compose rm -f job-fail` if they belong to `job-fail`. In environments with data, clean up only the specific lab resources you intend to remove.

## 4. `docker compose exec`: Running Commands Inside an Active Container

`exec` differs from `run`: it runs **an auxiliary process inside a running container**, creating no new container and leaving the service's main command unchanged.

Start Nginx:

~~~bash
docker compose up -d web
docker compose ps -a
~~~

Run an auxiliary command returning `0`:

~~~bash
docker compose exec -T web sh -c "echo inside-web; exit 0"
~~~

Run an auxiliary command returning `17`:

~~~bash
docker compose exec -T web sh -c "echo simulated-check-failed; exit 17"
~~~

When `exec` executes, the exit code received by the host shell reflects **the auxiliary command** (e.g., 17), while the main Nginx process stays running. `docker compose ps` can continue showing `web Up (healthy)`.

Therefore:

- An `exec` failure code **does not mean** the service's main process exited.
- `exec` failing can stem from the service not running, a missing executable, insufficient permissions, or the inner command returning non-zero. Read the exact error message.
- `docker compose exec` may allocate a TTY by default; use `-T` in CI so the command does not require an interactive terminal.

Practical scenario: running `docker compose exec -T db sh -c "..."` to check a query while the database daemon remains active. The query's exit code is the **check's result**, not the daemon's exit code.

## 5. `up -d`: CLI Succeeds Yet Containers Can Fail Afterward

Run:

~~~bash
docker compose up -d
docker compose ps -a
docker compose logs --tail=50 web
curl -i http://127.0.0.1:8080/
~~~

`up -d` requests creating/starting selected services and returns to the terminal. An exit code `0` means the Compose operation completed per its contract, **not** a long-term guarantee that Nginx remains alive, all healthchecks stay healthy, or HTTP serves expected responses.

Hypothetical example:

~~~text
$ docker compose up -d
[+] Running ...
$ echo $?
0

$ docker compose ps -a
NAME                 SERVICE   STATUS
exit-code-lab-web-1  web       Exited (1)
~~~

This is merely an illustrative scenario: the web process can start and crash right after `up -d` returns. The CLI code of `up -d` and Nginx's exit code are **two separate outcomes**.

### What About `docker compose up -d --wait`?

Compose v2 provides `--wait` to wait for services to reach **running** or **healthy** (if a healthcheck is configured), with a timeout configurable via `--wait-timeout`. Example:

~~~bash
docker compose up -d --wait --wait-timeout 60 web
~~~

This command is stronger than `up -d` because it waits for status signals before reporting completion. If a service fails to meet the condition within the timeout, the CLI can return a non-zero code. Even so, `healthy` is only as good as the designed healthcheck. An endpoint merely returning `200` from Nginx does not prove the database, queue, or business flow works.

**Sound workflow for web/API:** `config -q` → `up -d --wait` → actual HTTP requests → inspect `ps` and `logs` if requests fail.

### Commands That Only Observe State

~~~bash
docker compose ps -a
docker compose logs --tail=100 web
docker compose port web 80
~~~

When these commands return `0`, it means **the CLI query/operation** succeeded. For example, `logs` may contain `ERROR` lines yet `docker compose logs` still returns `0` because it merely displays logs. To fail CI on application errors, test endpoints or run tests with clear exit codes rather than grepping a log line to infer outcomes.

## 6. `docker compose up --exit-code-from` in Integration Testing

When you want a **single command** to start a stack, run tests, and return test results to CI, select the test service as the exit-code source.

In our lab, `smoke-test` calls Nginx over the Compose network and returns `0` on success; a non-zero `wget` makes `sh -e` exit non-zero, so `Smoke test PASS` is not printed.

Run:

~~~bash
docker compose --profile tests up --exit-code-from smoke-test
~~~

With this invocation, Compose starts `web` and `smoke-test`, waits for `web` to become `healthy` per `smoke-test`'s `depends_on`, and waits for the test to exit. `--exit-code-from smoke-test` **uses the specified service's exit code** as `up`'s return code and implicitly enables `--abort-on-container-exit`: once any container exits, Compose stops the remaining containers in that run group.

Reading the outcome accurately:

- If `smoke-test` finishes and returns `0`, the command normally exits `0`.
- If `smoke-test` fails with a non-zero code, the CLI can return that code so CI marks the run failed.
- If another container exits before the test, or initialization/healthcheck fails, read CLI messages and logs. **Do not automatically equate** exit codes in such failure cases with a full test-suite result.
- This command targets a **finite test lifecycle**. Do not use it thinking “start web forever”; once the test finishes, Compose stops the related containers.

### Distinguishing Three Testing Flags

| `docker compose up` Option | When Does It Stop the Container Group? | What Does the Exit Code Represent? |
|---|---|---|
| `--abort-on-container-exit` | Stops when **any** container exits (even with code 0). | Event-driven stop behavior; does not pick one specific service as CI source code. |
| `--abort-on-container-failure` | Stops if a container exits **non-zero**. | Focuses on catching failed containers; still requires test conventions and result inspection. |
| `--exit-code-from smoke-test` | Implicitly uses `--abort-on-container-exit`. | Takes **smoke-test**'s exit code as `up`'s exit code per flag semantics. |

`--abort-on-container-exit` and `--abort-on-container-failure` are distinct stopping modes; do not combine them expecting a new hybrid behavior. When using `--exit-code-from`, explicitly decide which test service is responsible for the final result.

### Why Not Just Run `docker compose up -d smoke-test`?

A test job is a finite process. `up -d` may report success right after requesting startup, while the job may exit `0` or `23` moments later; the shell/CI does not necessarily receive the job's exit code. For finite one-off jobs, use `docker compose run --rm -T smoke-test` or `up --exit-code-from smoke-test` depending on how you want dependent services' lifecycles managed.

If tests read/write databases or caches, use network, secret, and test data configurations isolated from real data. `depends_on: condition: service_healthy` helps with initial ordering, yet tests still need appropriate timeouts/retries if services become unavailable later.

## 7. When Is Exit Code `0` Still Not Enough?

There are cases where both CLI and process return `0`, yet output quality is inadequate:

1. The job finished, yet the script **never asserted** output data content.
2. The health endpoint returned `200 OK`, yet a database-backed API fails actual queries.
3. The test container merely printed `PASS` without calling the endpoint; the process exited `0` despite a broken application.
4. A pipeline had a failing test step, yet a trailing `echo "done"` or `tee` caused CI to see only the final command's exit code.

Therefore, exit codes are meaningful only when **success criteria are explicitly enforced inside the test program**. For example, a solid HTTP smoke test checks both status code and expected payload. A good migration exits `0` only after transactions and verification steps actually succeed.

### `depends_on` Is Not an Aggregate Exit-Code Propagator

In Compose, dependencies can have conditions:

~~~yaml
depends_on:
  db:
    condition: service_healthy
~~~

This waits for the database to become healthy when starting the dependent service. It **does not** mean a subsequent job automatically returns error codes of every dependency.

For finite init tasks like migrations, Compose also supports `service_completed_successfully` where applicable: the dependent service proceeds only after the waited-on job **completes successfully**. However, that condition handles orchestration ordering, not determining the **overall job** exit code your pipeline must observe.

A stack with database volumes can persist across multiple `down`/`up` cycles, so testing data persistence requires write → stop/recreate → read back; merely checking `up`'s exit code does not confirm data was retained. Only use `down -v` when discarding test data in named volumes is acceptable.

## 8. Avoiding Dropped Exit Codes in Shells and CI

### 8.1. Bash: Save the Error Code Before Printing Additional Logs

Example needing to report test failure while still collecting logs and cleaning up the stack:

~~~bash
#!/usr/bin/env bash

docker compose config -q || exit $?
docker compose up -d --wait --wait-timeout 60 web || exit $?

docker compose run --rm -T smoke-test
test_code=$?

if [ "$test_code" -ne 0 ]; then
  docker compose ps -a
  docker compose logs --tail=150 web
fi

docker compose down

exit "$test_code"
~~~

This illustrates the principle of **saving the test code into `test_code`** before invoking `ps`, `logs`, or `down`. In real operational scripts, use `trap` or CI `finally` mechanisms so cleanup runs even when `up` fails, and handle cleanup failures explicitly as well.

If using `set -e`, understand Bash's exceptions when commands appear inside `if`, `while`, `&&`, or pipelines. A terse snippet lacking proper error control can skip log collection on failure.

### 8.2. Bash: A `tee` Pipeline Can Mask Error Codes

Common pitfall:

~~~bash
docker compose run --rm -T job-fail | tee job.log
echo "$?"
~~~

In Bash without `pipefail`, `$?` on the next line typically captures `tee`'s exit code, which can be `0` even though the job returned `23`.

One way to handle it:

~~~bash
set -o pipefail
docker compose run --rm -T job-fail 2>&1 | tee job.log
job_code=$?
printf 'job code=%s\n' "$job_code"
~~~

`pipefail` is a feature of Bash and certain shells, **not** universal POSIX `/bin/sh`. For complex pipelines needing exact codes from each stage, Bash also provides the `PIPESTATUS` array; read it immediately because subsequent commands alter it. Keep log files containing secrets out of public artifacts.

### 8.3. PowerShell: Check `$LASTEXITCODE` and Use `finally`

Basic example:

~~~powershell
docker compose config -q
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

docker compose up -d --wait --wait-timeout 60 web
if ($LASTEXITCODE -ne 0) {
    docker compose logs --tail=100 web
    exit 1
}

docker compose run --rm -T smoke-test
$testCode = $LASTEXITCODE

if ($testCode -ne 0) {
    docker compose ps -a
    docker compose logs --tail=100 web
}

docker compose down
exit $testCode
~~~

As in the Bash example, the test exit code must be saved **immediately after running the test command**. For real CI, use a `try/finally` block or post-step so cleanup and log collection always run, even if `up` failed. Be careful when piping native program output in PowerShell if you need to preserve exact exit codes.

### 8.4. Which Outcome Should the Exit Code Reflect?

There is no single answer for every pipeline. Define clear conventions:

| Situation | Code CI Should Use |
|---|---|
| Config validation broken | Error code from `docker compose config -q` or equivalent pipeline error. |
| Failed to start stack | Setup/Compose error; **do not mislabel** as a business test failure. |
| Stack ready, smoke test failed | Test service/job code or a designated failure code. |
| Test passed yet log collection failed | Per CI policy: do not lose test result; still flag log failure if critical. |
| Test passed yet cleanup failed | Per CI policy: may fail pipeline due to leftover resources, clearly labeled as a cleanup error. |

Good organization separates **setup**, **test**, and **cleanup**, each producing distinct failure evidence. Test outcome should never depend on the last command's exit code if that command was merely cleanup.

## 9. When Containers Are Stopped, Restarted, or Killed

Compose lifecycle commands have specific meanings:

~~~bash
docker compose stop web
docker compose start web
docker compose restart web
docker compose ps -a
docker compose logs --tail=100 web
~~~

- `stop` asks processes to stop, typically via SIGTERM and after a grace period possibly SIGKILL. The exit code of the **`docker compose stop` command** indicates whether the control action succeeded; it is not an app-defined business outcome code.
- `restart` stops then starts the container again; the old stop's exit code and the new run's status must not be conflated into one business result.
- `start` restarts an existing container when applicable; unlike `up`, it does not create new containers or apply full config edits.
- `kill` sends a signal to terminate processes. Useful for fault-recovery testing, not for representing a failed business test.

If you see `Exited (137)`, inspect logs, `stop_grace_period` configuration, Docker OOM info, and whether an operator ran `kill`. Do not look at the number alone and declare “definitely out of RAM”. If a service has `restart: always` or `unless-stopped`, containers may auto-restart; watch restart counts, current state, and logs across runs.

**Important note:** Codes `137` and `143` follow common Unix signal conventions, yet an app or runtime can return similar codes on its own. Always investigate context rather than guessing from a single number.

## 10. Troubleshooting by Symptom

| Observation | Valid Conclusion | Next Step |
|---|---|---|
| `docker compose config -q` returns `0` | Compose accepts the config model. | Run `up` and verify runtime. |
| `docker compose up -d` returns `0`, then `web Exited (1)` | Initial start command finished, then web process errored. | `docker compose logs web`, check command/entrypoint, mounts, and env vars. |
| `docker compose ps` returns `0` yet table shows `Exited (23)` | Query command succeeded; a container exited with code 23. | Identify container, read logs or `inspect State.ExitCode`. |
| `docker compose exec -T web ...` returns `17` while `web` remains healthy | Auxiliary `exec` process failed; does not prove main process failed. | Check auxiliary command, inputs, and actual HTTP test. |
| `docker compose logs web` returns `0` even with `ERROR` in logs | Log viewing succeeded; `ERROR` lines do not alter `logs` exit code. | Fix root cause from logs and add checks with explicit exit codes. |
| `run --rm` job returns `23` | Usually reflects the job process running and exiting 23. | Read output; verify it was not a Compose startup error. |
| Healthcheck `unhealthy` while process stays `running` | Main process still runs, healthcheck criteria unmet. | Check healthcheck command, dependencies, logs, and real requests. |
| `up --exit-code-from smoke-test` non-zero | Designated test or setup phase failed. | Distinguish whether test ran; inspect test and dependency logs. |
| Code `137` appears | Possibly SIGKILL/OOM or program-returned code. | Check `State.OOMKilled`, logs, memory limits, and stop/kill actions. |
| CI reports `0` despite failing job | Exit code masked by trailing command or pipeline. | Save `$?`/`$LASTEXITCODE` immediately; check `pipefail` and final exit rules. |

### Investigation Flow for a Failed Test Run

~~~mermaid
flowchart TD
    A["CI or terminal receives non-zero exit code"] --> B{"Did Compose create and run the test container?"}
    B -->|No| C["Check config, Docker Engine,<br/>image, ports, network, secrets"]
    B -->|Yes| D["Inspect logs of test and dependencies"]
    D --> E{"Did test finish and return its own error code?"}
    E -->|Yes| F["Check assertions, inputs,<br/>HTTP/DB/queue, and outputs"]
    E -->|No| G["Check signals, OOM, timeouts,<br/>healthchecks, and wait conditions"]
    C --> H["Fix setup, rerun"]
    F --> H
    G --> H
~~~

Never rely on one check to replace all others: `config` validates the model; `ps`/`inspect` show lifecycle; `logs` show error traces; actual requests, database queries, or business tests confirm the system performs the desired work.

## 11. Practice Exercises to Verify Understanding

### Exercise A — Exit Codes of Two Jobs

Run both commands and save their respective codes in the shell:

~~~bash
docker compose run --rm -T job-ok
docker compose run --rm -T job-fail
~~~

**Success criteria:** Distinguish `0` and `23`, and explain why `--rm` prevents leftover job containers while leaving you with no container to `inspect` afterward.

### Exercise B — `exec` Process Does Not Stop `web`

~~~bash
docker compose up -d web
docker compose exec -T web sh -c "exit 17"
docker compose ps -a
curl -i http://127.0.0.1:8080/
~~~

**Success criteria:** Observe the auxiliary command's non-zero code while `web` stays running and serves HTTP; explain the different exit-code layers. If using another host port via `WEB_PORT`, adjust the test URL accordingly.

### Exercise C — Run Smoke Test Like a CI Session

~~~bash
docker compose --profile tests up --exit-code-from smoke-test
~~~

**Success criteria:** State which service determines Compose's exit code, why `web` is started before testing, and what happens to the stack when `smoke-test` finishes. Then temporarily edit the URL to `http://web:9999/` in `smoke-test` to induce a connection error, rerun, and observe the non-zero exit code. Restore the correct URL afterward.

### Exercise D — Catching a Masked Error Code

In Bash, run `docker compose run --rm -T job-fail | tee job.log`, inspect `$?`, then retry with `set -o pipefail` enabled. Explain why `tee`'s `0` can mask the job's `23`. In PowerShell, capture the exit code via `$LASTEXITCODE` right after calling the native command.

### Exercise E — Designing Tests with a Database

Suppose you add a `db` (MariaDB) service with a named volume, healthcheck, and secret file. Describe a test job that: waits for DB readiness → writes a test record → queries to confirm → returns `0` only if data matches. Specify which errors must fail CI and how to preserve test data across reruns using volumes. Remember not to print secret files to logs during diagnostics, and that `docker compose down -v` deletes project-managed named volumes.

### Review Questions

1. Why can `docker compose ps` return exit code `0` while still displaying a container as `Exited (1)`?
2. Is a migration job `Exited (0)` an error? How does it differ from a web server unexpectedly showing `Exited (0)`?
3. Does `docker compose up -d` returning `0` guarantee all dependencies are healthy? What additional check does `--wait` add, and what does it still miss?
4. How do `docker compose run --rm -T job-fail`, `docker compose exec -T web ...`, and `docker compose up --exit-code-from smoke-test` differ in exit-code scope?
5. Why is `137` insufficient to conclude OOM? What additional info should you inspect?
6. If CI only takes the final exit code of `docker compose down`, what is the risk and how should the script be fixed?

**Takeaway:** An exit code always has a **subject and a moment in time**: a job process, a container's main process, an `exec` sub-command, or the Compose CLI command itself. In multi-service stacks, sound exit-code management means choosing the service responsible for the outcome, gathering evidence from `ps`/`inspect`/`logs`, verifying real behavior, and preserving failure codes when reporting back to pipelines.
