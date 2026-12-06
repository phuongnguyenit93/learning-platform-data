# Distinguishing CMD from CMD-SHELL in Docker Compose healthchecks

In Docker Compose, a service can be in the `running` state while the application inside is not yet able to serve requests: the web server has not opened its port, the database is not ready, or the program has become unresponsive. **Healthchecks** allow Docker to periodically run a check **inside the container** and assign a status of `starting`, `healthy`, or `unhealthy`.

Two common ways to write `healthcheck.test` are **`CMD`** and **`CMD-SHELL`**. They differ in **how the command is executed**: `CMD` invokes a program directly with a list of arguments, whereas `CMD-SHELL` passes a string to a shell for interpretation. Choosing the wrong one can cause `||` to be treated as literal text, environment variables not to expand, or a command to accidentally return exit code `0` even when the check failed.

This lesson belongs to the **Health and Restarts** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The goal is to write accurate healthchecks for multi-service stacks with networks, volumes, secrets, and startup dependencies; know how to diagnose broken probes; avoid confusing `unhealthy` with restart policies; and practice with reproducible Docker Compose setups.

## 1. Learning outcomes

After this lesson, you will be able to:

1. Write `["CMD", "executable", "arg1", ...]` and `["CMD-SHELL", "command ..."]` correctly.
2. Distinguish a direct argument list from a command string interpreted by a shell.
3. Understand how healthchecks are evaluated using exit codes, timeouts, and failure counters.
4. Use `$$` in Compose when you need the shell **inside the container** to expand environment variables.
5. Choose `interval`, `timeout`, `retries`, and `start_period` appropriate for startup duration.
6. Distinguish **healthy/unhealthy** from **running/exited** and **restart** policies.
7. Write a meaningful `depends_on: condition: service_healthy` without relying on it to automatically recover connections later.
8. Run a lab comparing both healthcheck forms, intentionally create an unhealthy container, and observe the difference between a failing probe and a failing main process.

**Prerequisites:** Docker Engine/Docker Desktop, Docker Compose plugin, and permission to use the daemon. The lesson uses `python:3.12-alpine`, which may need to be pulled on the first run. Host ports `8080` and `8081` are bound only to loopback for the lab environment.

## 2. Where does a healthcheck execute?

Consider this structural example:

```yaml
services:
  api:
    image: python:3.12-alpine
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 10s
      timeout: 3s
      retries: 3
```

The snippet above **only illustrates syntax**: no server is declared listening on port `8000` yet. The lab later in this lesson provides a complete HTTP server.

Three boundaries to remember:

- **Where it runs:** the healthcheck runs inside the container being checked. `127.0.0.1` is **the container's loopback**, not the host's loopback or another service's.
- **Available software:** the invoked executable—such as `python`, `curl`, `wget`, or `sh`—must exist in the image's filesystem. Tools installed on the host do not automatically appear inside the container.
- **Signal:** the check program must exit with the **right exit code**. Printing the word `healthy` has no effect if the exit code indicates failure.

### 2.1. Exit codes and states

| Exit code | Interpretation | Note |
| --- | --- | --- |
| `0` | Check succeeded | Docker can mark the container `healthy` |
| `1` | Check failed | Docker records a probe failure |
| `2` | Reserved value in healthchecks | Do not use it to represent a custom "warning" |

A probe that hits `timeout` is also treated as unsuccessful. The `unhealthy` state usually only appears after **consecutive failures** reaching `retries`, taking `start_period` into account.

Do not equate:

| Docker state | Health state | Situation |
| --- | --- | --- |
| `running` | `starting` | PID 1 is running, not enough health information yet |
| `running` | `healthy` | PID 1 is running, recent probes passed |
| `running` | `unhealthy` | PID 1 is still running, but probes failed consecutively |
| `exited` | Periodic probes no longer active | The main process has stopped |

**A healthcheck only reflects what you explicitly define.** A check that always runs `exit 0` can report healthy even when the application is down. Probes should verify a genuinely meaningful operational condition.

## 3. CMD: running a program directly via an argument list

Syntax:

```yaml
healthcheck:
  test:
    - CMD
    - python
    - -c
    - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
```

It can be written on one line:

```yaml
healthcheck:
  test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"]
```

Docker invokes the `python` executable with **two arguments**: `-c` and the Python code string. **There is no automatic shell** parsing the command.

Therefore:

- `&&`, `||`, `|`, `;`, `>`, and shell quotes have no special shell meaning inside argument elements.
- There is no automatic shell variable expansion like `$HOME` or `$POSTGRES_USER`.
- `/bin/sh` is not strictly required. This is an advantage for minimal or distroless images, though the direct executable must still exist.
- An explicit argument list reduces escaping mistakes and clarifies which command is responsible for the exit code.

### 3.1. Typical mistake

```yaml
# WRONG INTENT: || is not a shell operator here.
healthcheck:
  test:
    - CMD
    - wget
    - -q
    - -O
    - /dev/null
    - "http://127.0.0.1:8000/health || exit 1"
```

This passes the string `http://127.0.0.1:8000/health || exit 1` as **a single URL argument**, and never executes `exit 1`.

If `wget` is already in the image and returns an appropriate failure exit code on its own, use:

```yaml
healthcheck:
  test: ["CMD", "wget", "-q", "-O", "/dev/null", "http://127.0.0.1:8000/health"]
```

If `|| exit 1` is mandatory, use `CMD-SHELL`.

**An easily misunderstood exception:** `["CMD", "sh", "-c", "check || exit 1"]` still starts with `CMD`, but **you explicitly asked to run `sh -c` as a program**. Thus a shell is still invoked inside. "CMD does not automatically run a shell" does not mean CMD cannot invoke a shell explicitly.

## 4. CMD-SHELL: a command string interpreted by a shell

Example:

```yaml
healthcheck:
  test:
    - CMD-SHELL
    - >-
      python -c 'import urllib.request; urllib.request.urlopen("http://127.0.0.1:8000/health", timeout=2)' || exit 1
```

The second element is **a single command string**. Docker uses the container's appropriate shell to run that string. On typical Linux images, this uses `/bin/sh -c`; Bash is not present by default. On Windows containers, the shell and quoting may differ.

### 4.1. When is a shell needed?

| Feature | Example | Effect |
| --- | --- | --- |
| Chaining conditions | `check-one && check-two` | Passes only when the condition chain succeeds |
| Exiting on failure | `check || exit 1` | Preserves failure outcome |
| Runtime variable expansion | `"$POSTGRES_USER"` | Shell reads the container's environment |
| Checking files | `test -r /run/secrets/example` | Does not need to print secret file contents |
| Pipes | `producer \| consumer` | Must pay attention to the exit code of the last command |
| Redirection | `check > /tmp/output` | Requires write permission; usually unnecessary in probes |

**Example that easily causes a false healthy:**

```yaml
# NOT RECOMMENDED: the trailing echo can mask a wget failure.
healthcheck:
  test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:8000/health; echo checked"]
```

If `wget` fails, `echo` still runs and normally exits with `0`. Docker may falsely report healthy. Fix:

```yaml
healthcheck:
  test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:8000/health || exit 1"]
```

If the shell string **has only a single check command** that properly returns non-zero on failure, the shell's exit code usually already reflects the failure; `|| exit 1` is optional but makes the intent explicit.

### 4.2. String form also carries CMD-SHELL semantics

```yaml
healthcheck:
  test: "wget -q -O /dev/null http://127.0.0.1:8000/health || exit 1"
```

This is the **string-form** equivalent to `CMD-SHELL`, not the exec `CMD` form. When you want reviewers to see the distinction immediately, write an explicit list starting with `CMD` or `CMD-SHELL`.

### 4.3. Limitations to consider

- The image needs a compatible shell; distroless/`scratch` images may not have one.
- Easy to make mistakes with quotes, conditional chains, pipes, or variables.
- Embedding untrusted data into a shell command string risks **shell injection**.
- Data written to probe stdout/stderr can be stored by Docker in health history.
- `CMD-SHELL` does not inherently make a probe more accurate. If a dedicated check binary exists, `CMD` is usually easier to maintain.

## 5. Comparing to choose properly

| Criterion | CMD | CMD-SHELL |
| --- | --- | --- |
| Form | `["CMD", "tool", "arg"]` | `["CMD-SHELL", "tool && other"]` |
| Automatic shell | **No** | **Yes** |
| Needs `/bin/sh` in Linux container | No, if another executable is available | Usually yes |
| `&&`, `||`, pipes | Not interpreted | Interpreted by the shell |
| Shell variable expansion | No | Yes, after Compose interpolation |
| Passing arguments | Explicit list | Depends on quoting within a single string |
| Minimal images | Can fit well | May fail due to missing shell |
| Checking one tool with clear exit code | **Preferred** | Works, though unnecessary |
| Checking multiple conditions / runtime env vars | Use a dedicated script/binary | **Suitable when shell is needed** |

**Rule of thumb:** choose `CMD` when the check can be expressed as an executable and arguments; choose `CMD-SHELL` when shell logic is genuinely required, and verify the exit status of the entire command string.

## 6. Variable interpolation in CMD-SHELL: two different phases

Compose processes variables when **reading YAML**, whereas the `CMD-SHELL` shell expands variables **when the healthcheck runs inside the container**.

PostgreSQL example:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: demo
      POSTGRES_PASSWORD: demo-only-change-me
      POSTGRES_DB: demo
    healthcheck:
      test:
        - CMD-SHELL
        - 'pg_isready -U "$${POSTGRES_USER}" -d "$${POSTGRES_DB}"'
      interval: 10s
      timeout: 3s
      retries: 5
```

The password in the example is just a **dummy string for learning**. In real environments, supply credentials via secrets/a secret manager and do not print them to logs.

### 6.1. Why must $$ be used?

| String in Compose | Who processes it? | Result |
| --- | --- | --- |
| `${POSTGRES_USER}` | Compose interpolation from the host env invoking Compose | May be substituted before the container is created |
| `$${POSTGRES_USER}` | Compose preserves `${POSTGRES_USER}`, runtime shell processes it | Uses `POSTGRES_USER` inside the container |
| `"$POSTGRES_USER"` as a CMD argument | No automatic shell | Stays literal unless the executable resolves it itself |

If you write `${POSTGRES_USER}` in YAML, Compose looks in the **host's** shell/`.env`. That source does not necessarily match the service's `environment: POSTGRES_USER: demo`. When you want the container's shell to expand it, use `$${POSTGRES_USER}`.

**CMD does not expand variables** even when escaped:

```yaml
healthcheck:
  test: ["CMD", "pg_isready", "-U", "$$POSTGRES_USER"]
```

Compose preserves the `$POSTGRES_USER` argument, but there is no shell to convert it to `demo`. If the executable has its own interface for reading env vars, use that interface; if shell expansion is needed, use `CMD-SHELL` or an intentionally invoked script.

### 6.2. Do not print secrets from probes

```yaml
# DO NOT USE with real credentials.
healthcheck:
  test: ["CMD-SHELL", "echo password=$$DB_PASSWORD; check-command"]
```

Docker can store probe output in healthcheck metadata. Anyone with appropriate Docker API permissions can view it. Probes should only indicate **status**, without printing passwords, tokens, URLs containing credentials, or Authorization headers.

## 7. interval, timeout, retries, and start_period

Example:

```yaml
healthcheck:
  test: ["CMD", "python", "-c", "import sys; sys.exit(0)"]
  interval: 10s
  timeout: 3s
  retries: 3
  start_period: 20s
```

This is only a structural example: a probe that always runs `exit 0` **does not measure application readiness**.

| Property | Purpose | Notes |
| --- | --- | --- |
| `test` | Check command | Not the container's `command` |
| `interval` | Periodic healthcheck cadence | Does not guarantee exact wall-clock precision |
| `timeout` | Maximum time for a single probe | Exceeding it counts as a failure |
| `retries` | Consecutive failures to transition to unhealthy | A single failure is usually not enough |
| `start_period` | Grace window during service startup | Failures during grace normally do not count; a pass can end grace |
| `start_interval` | Check cadence during startup if version supports it | Verify Docker Engine and Compose plugin compatibility |

Do not compute the exact unhealthy timestamp with a rigid formula in every case; probe start time, execution duration, grace period, and interleaved passes all affect it.

```mermaid
stateDiagram-v2
    [*] --> starting: Starts running
    starting --> healthy: Probe exits 0
    starting --> unhealthy: Enough failures outside grace
    healthy --> unhealthy: Enough consecutive failures
    unhealthy --> healthy: Probe exits 0
    healthy --> healthy: Probe continues passing
    unhealthy --> unhealthy: Probe continues failing
```

A proper probe should be **fast**, have a timeout, avoid mutating data, avoid heavy repeated queries, and not depend unnecessarily on external services. The signal should be meaningful enough to indicate readiness without causing flapping from brief minor blips.

## 8. Lab: two healthy forms and one intentionally unhealthy probe

We use **a single** `compose.yaml` file to spin up three Python HTTP server containers running the exact same code:

- `web-cmd`: `CMD` healthcheck invoking Python directly.
- `web-shell`: `CMD-SHELL` healthcheck invoking Python through a shell with `|| exit 1`.
- `web-unhealthy`: intentionally checks a URL returning HTTP 404; the main process continues running with `restart: on-failure`.

### 8.1. Complete compose.yaml file

Create a `healthcheck-forms-lab` directory and `compose.yaml` file:

```yaml
name: healthcheck-forms-lab

services:
  web-cmd:
    image: python:3.12-alpine
    command: &http_server
      - python
      - -u
      - -c
      - |
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path == "/health":
                    status, body = 200, b"ok\n"
                else:
                    status, body = 404, b"not-found\n"
                self.send_response(status)
                self.send_header("Content-Type", "text/plain")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, fmt, *args):
                print("HTTP request handled", flush=True)

        print("HTTP server ready", flush=True)
        ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
    ports:
      - "127.0.0.1:8080:8000"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 5s

  web-shell:
    image: python:3.12-alpine
    command: *http_server
    ports:
      - "127.0.0.1:8081:8000"
    healthcheck:
      test:
        - CMD-SHELL
        - >-
          python -c 'import urllib.request; urllib.request.urlopen("http://127.0.0.1:8000/health", timeout=2)' || exit 1
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 5s

  web-unhealthy:
    image: python:3.12-alpine
    profiles: ["failure-demo"]
    command: *http_server
    restart: on-failure
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/not-found', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 2
```

**Why does this lab work well?**

1. The Python image already includes the `python` executable; no need to assume `curl` or `wget` exists.
2. Python Alpine includes `/bin/sh` to support `CMD-SHELL`.
3. `&http_server` and `*http_server` are a **YAML anchor/alias** to reuse the startup command for the same HTTP server; they do not change the semantics of the probe.
4. Each container listens on port **8000** in its own network namespace. The two **host** ports 8080 and 8081 are only for accessing from outside the containers.
5. Probes use `127.0.0.1:8000` **inside the container**, not the host published ports.
6. `web-unhealthy` belongs to a separate profile to avoid cluttering the two healthy tests.
7. No real secrets or named volumes; no Dockerfile or separate code files required.

**Do not confuse** `command: *http_server` (the **PID 1/application** command) with `healthcheck.test` (the command Docker runs **periodically**). Nor is the keyword `CMD` inside healthcheck the Dockerfile `CMD` defining how the application starts.

### 8.2. Start the two healthy services

Inside the lab directory:

```bash
docker compose version
docker compose config --quiet
docker compose up -d web-cmd web-shell
docker compose ps
```

After successful probe rounds, both should normally show the `healthy` status. During the first few seconds, they may show `starting`.

From the host machine:

```bash
curl -fsS http://127.0.0.1:8080/health
curl -fsS http://127.0.0.1:8081/health
```

In PowerShell where `curl` may be aliased, use `curl.exe` if needed. Each request returns:

```text
ok
```

This is the exact same HTTP target tested in two ways: `CMD` invokes Python directly, while `CMD-SHELL` launches Python through a shell.

### 8.3. Inspect the created healthchecks

Get the IDs:

```bash
docker compose ps -q web-cmd
docker compose ps -q web-shell
```

Substitute the real IDs for the placeholders:

```bash
docker inspect <WEB_CMD_ID> --format '{{json .Config.Healthcheck.Test}}'
docker inspect <WEB_SHELL_ID> --format '{{json .Config.Healthcheck.Test}}'
docker inspect <WEB_CMD_ID> --format '{{.State.Health.Status}}'
docker inspect <WEB_SHELL_ID> --format '{{.State.Health.Status}}'
```

`.Config.Healthcheck.Test` shows whether Docker received **CMD or CMD-SHELL**; `.State.Health.Status` shows the evaluated status.

To see the exit codes of the most recent probe runs:

```bash
docker inspect <WEB_CMD_ID> --format '{{range .State.Health.Log}}{{println .ExitCode}}{{end}}'
```

When succeeding, checks normally return `0`. **Note:** probe output lives in **Docker health history**, and does not appear by default in `docker compose logs` (which mainly shows the application process's stdout/stderr).

### 8.4. Run the intentionally unhealthy service

Invoke the profile service **explicitly**:

```bash
docker compose up -d web-unhealthy
docker compose ps
```

The `/not-found` endpoint returns HTTP 404, Python's `urllib.request.urlopen` raises `HTTPError`, and the probe exits non-zero. After enough failures, Docker marks `web-unhealthy` as `unhealthy`.

Get the container ID:

```bash
docker compose ps -q web-unhealthy
```

Use the real ID:

```bash
docker inspect <WEB_UNHEALTHY_ID> --format '{{.State.Status}}'
docker inspect <WEB_UNHEALTHY_ID> --format '{{.State.Health.Status}}'
docker inspect <WEB_UNHEALTHY_ID> --format '{{.RestartCount}}'
```

While the HTTP server remains fine, typical output is:

```text
running
unhealthy
0
```

This is **not a contradiction**. `restart: on-failure` watches for PID 1 exiting with an error code; in the lab, PID 1 is still running and only the **probe** is failing. Docker does not auto-restart solely because a healthcheck is unhealthy.

Test the good endpoint directly inside the container:

```bash
docker compose exec web-unhealthy python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2).status)"
```

Expected result:

```text
200
```

The service serves HTTP normally, but **the healthcheck picked the wrong endpoint**. This calls for fixing the probe, not rushing into endless restarts.

### 8.5. Fix the probe and reapply

In `web-unhealthy.healthcheck.test` inside `compose.yaml`, change the URL path `/not-found` to `/health`:

```yaml
# Just the line to change, not a standalone Compose file:
- "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
```

Then run:

```bash
docker compose config --quiet
docker compose up -d web-unhealthy
docker compose ps
```

Compose recreates the container if needed to apply the new healthcheck definition. After a successful probe, the service transitions to `healthy`. **Running only `docker compose restart` does not guarantee that a modified Compose file will take effect**, because restart keeps the old container configuration.

### 8.6. Clean up the lab

```bash
docker compose --profile failure-demo down
```

Include the profile when cleaning up so the intentional failure service is also removed. `-v` is unnecessary; the lab has no named volumes. With a real PostgreSQL stack, avoid `down -v` because it can delete persistent data.

## 9. Healthcheck vs. restart policy vs. depends_on

| Mechanism | Observes or coordinates | Auto-restarts on unhealthy? |
| --- | --- | --- |
| `healthcheck` | Probe run outcomes and health status | **No** |
| `restart: on-failure` | PID 1 exiting non-zero | **Not from healthcheck alone** |
| `restart: always` | Process lifecycle per Engine rules | **Not from healthcheck alone** |
| `restart: unless-stopped` | Container lifecycle, respecting stopped state | **Not from healthcheck alone** |
| `depends_on: condition: service_healthy` | Waits for dependency to become healthy at startup | **No**, not a continuous controller |
| `docker compose restart SERVICE` | Administrative command restarting the current container | Distinct from applying a new configuration |
| `docker compose up -d SERVICE` | Reconciles desired config, may recreate | Not a health-state self-healing mechanism |

**Conclusion:** an `unhealthy` container can remain `running` for a long time. Standard Docker Engine/Compose restart policies **do not automatically restart merely because a healthcheck turns unhealthy**. Acting on health status requires an external monitoring/controller system with strategies to prevent restart loops.

Dependency example:

```yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: demo
      POSTGRES_PASSWORD: demo-only-change-me
      POSTGRES_DB: demo
    healthcheck:
      test:
        - CMD-SHELL
        - 'pg_isready -U "$${POSTGRES_USER}" -d "$${POSTGRES_DB}"'
      interval: 5s
      timeout: 3s
      retries: 5
```

This is a **mechanism illustration**; `example/api:1.0` is just a placeholder. In real deployments, PostgreSQL needs persistent data in a volume and credentials must be protected.

- `service_healthy` makes Compose **wait for the DB to be healthy when starting the API**, not automatically reconnect if the DB breaks afterward.
- A DB healthcheck does not prove the API has the **right login permissions** or a compatible schema.
- `depends_on` does not replace a shared network, service name DNS, or application timeouts/retries.
- `pg_isready` indicates connection readiness, not a business smoke test using the API's credentials.
- If the DB data directory already contains data, changing `POSTGRES_PASSWORD` in the Compose environment **does not automatically change** an existing role's password.

## 10. Troubleshooting CMD/CMD-SHELL errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `CMD` does not understand `|| exit 1` | Passed as a literal string | Switch to `CMD-SHELL` or rely solely on the executable's exit code |
| `CMD-SHELL` reports missing `/bin/sh` | Image has no shell | Use `CMD` with a dedicated binary/script |
| `curl: not found`, `wget: not found` | Tool missing from image | Use an executable present in the container |
| Shell command prints error yet health passes | Trailing command like `echo` returns 0 | Fix the command string and preserve the failure exit code |
| Variable `POSTGRES_USER` empty/wrong | Interpolated early by Compose or CMD lacks shell expansion | Use `$${POSTGRES_USER}` with `CMD-SHELL`, verify env |
| Probe hits host port instead of internal port | Confused network namespaces | Inside the container, use the target container port |
| Manual test returns HTTP 200 yet probe is unhealthy | Probe uses a different URL, timeout, or tool | Inspect `.Config.Healthcheck.Test` and run the exact command |
| Health state remains `starting` | Not enough probes/grace elapsed or server not ready | Check logs, interval, start_period, timeout |
| `unhealthy` yet `RestartCount=0` | PID 1 is still running | Expected behavior, not a broken restart policy |
| API blocked by `service_healthy` | Dependency is not healthy yet | Debug the dependency's healthcheck and logs |
| Healthy yet API cannot query DB | Auth/schema/network details not covered by probe | Test DNS, TCP, permissions, and business logic separately |
| Changed healthcheck in YAML but restart did not update it | Restart preserves the container config | Use `docker compose up -d SERVICE` |
| Token appears in Docker inspect | Probe prints secrets or embeds credentials in command | Fix probe, rotate/revoke exposed secrets |

### 10.1. Safe debugging sequence

1. Run `docker compose config --quiet` to validate the model without printing full configs containing secrets.
2. Check `docker compose ps -a`: is the container running or exited? Is health starting or unhealthy?
3. Read `docker compose logs --tail=50 SERVICE` for main process errors.
4. Grab the container ID and inspect `.Config.Healthcheck.Test`, `.State.Health.Status`, and probe exit codes.
5. Run the **exact check command** inside the container using `docker compose exec`, not just on the host.
6. Verify the executable, file permissions, network namespace, internal port, and runtime env.
7. Verify the **true** exit status of the check; make sure no other command masks it.
8. Fix Compose, apply with `docker compose up -d SERVICE`, and monitor health state.

**Caution:** `docker inspect` and health history can contain sensitive output/metadata. Never dump full environments, tokens, or connection strings into CI logs, issues, or chats. If a secret is exposed, revoke it at the authentication source.

## 11. Self-check

**Q1.** Does `["CMD", "curl", "-f", "http://127.0.0.1:8000/health"]` automatically open a shell?

**Answer:** No. Docker runs `curl` directly and uses the executable's exit code; the image must contain `curl`.

**Q2.** When should `CMD-SHELL` be used instead of `CMD`?

**Answer:** When you need `||`/`&&` operators, pipes, redirection, or shell variable expansion without using a dedicated script/binary.

**Q3.** Which form is `test: "curl -f http://localhost/ || exit 1"`?

**Answer:** String form equivalent to `CMD-SHELL`, not `CMD` exec.

**Q4.** Does `CMD` automatically expand a `$POSTGRES_USER` argument?

**Answer:** No. The program may read env vars on its own, but `CMD` does not perform shell expansion.

**Q5.** Why do Compose healthchecks using `CMD-SHELL` often write `$${POSTGRES_USER}`?

**Answer:** So Compose preserves the `$` sign, allowing the shell inside the container to expand the variable at runtime.

**Q6.** Why can `check; echo done` be wrong?

**Answer:** The exit code of `echo done` is usually 0 and can mask a failure from `check`.

**Q7.** Is a `running (unhealthy)` container with `restart: on-failure` a contradiction?

**Answer:** No. PID 1 is still running; restart policies do not trigger merely because a probe fails.

**Q8.** Why does the healthcheck in the lab call `127.0.0.1:8000` instead of host port `8080`?

**Answer:** The probe runs inside the container where the server listens on 8000; 8080 is the published port on the host.

**Q9.** Does `depends_on: service_healthy` automatically reconnect the API after the DB goes down for an hour?

**Answer:** No. It coordinates startup; the application still needs retry and reconnect logic.

**Q10.** After changing `test`, does running only `docker compose restart` apply the new YAML healthcheck?

**Answer:** Not guaranteed. Use `docker compose up -d SERVICE` to update container configuration.

**Q11.** If an image has no `/bin/sh` but has `/app/check-health`, what should be used?

**Answer:** `test: ["CMD", "/app/check-health"]` if the executable returns appropriate exit codes.

**Q12.** Why is a probe that prints a password still a design flaw even if its exit code is right?

**Answer:** Output can be stored in health history and viewed via Docker inspect, causing a leak. Probes should only report status and never output credentials.

## 12. Practical checklist

- [ ] The probe executable exists **inside the image**.
- [ ] `CMD` is used for a single program/arguments; `CMD-SHELL` is used when a shell is required.
- [ ] The container OS shell matches when using `CMD-SHELL`.
- [ ] The final exit code reflects **the check result**, not masked by `echo`/pipes.
- [ ] Variables are interpolated properly on the host or inside the container as intended.
- [ ] Ports and `localhost` are understood relative to the **container namespace**.
- [ ] The probe is lightweight, has a timeout, and does not modify application data.
- [ ] Interval, retries, and start period values suit startup behavior.
- [ ] Probe logs contain no secrets.
- [ ] Docker health state and exit codes are inspected during diagnosis.
- [ ] `unhealthy` is not confused with an exited process or restart policy.
- [ ] Consumers have retry/reconnect logic when dependencies fail after startup.
- [ ] Named volumes/databases are never deleted just to fix a healthcheck.

## 13. Key takeaways

- **CMD:** runs an executable and explicit arguments directly; **no automatic shell**.
- **CMD-SHELL:** runs **a command string through a shell**; understands `&&`, `||`, pipes, and runtime variables, but requires a shell to exist.
- **String-form** `healthcheck.test` is equivalent to `CMD-SHELL`.
- **Exit code** determines the outcome, not text printed to stdout.
- **Compose interpolation** and **shell runtime expansion** are two separate steps; use `$$` when preserving `$` for the container's shell.
- Probes use **the container's tools and network**, never implicitly the host's tools/ports.
- **Unhealthy does not automatically trigger a restart policy** if the main process is still running.
- **depends_on: condition: service_healthy** coordinates startup but does not automatically restore connections later.
- Healthchecks do not replace authentication, backups, secrets management, or business testing.

### Official references

- [Docker Docs — Compose services: healthcheck](https://docs.docker.com/reference/compose-file/services/#healthcheck)
- [Docker Docs — Dockerfile HEALTHCHECK](https://docs.docker.com/reference/dockerfile/#healthcheck)
- [Docker Docs — Compose services: restart](https://docs.docker.com/reference/compose-file/services/#restart)
- [Docker Docs — Control startup and shutdown order](https://docs.docker.com/compose/how-tos/startup-order/)
- [Docker Docs — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/)
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/)

By distinguishing **CMD direct execution** from **CMD-SHELL execution via a shell**, you can write checks with fewer false alarms, diagnose container states accurately, and avoid conflating healthchecks, restarts, dependencies, and persistent data.
