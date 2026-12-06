# Using up --wait according to Compose CLI capabilities

In the **Health and Restarts** chapter of the **DEVOPS_DOCKER_COMPOSE** module, a common issue in development and integration testing is that `docker compose up -d` returns success, yet the API, database, or web server is not actually ready. A test suite started right away can hit `connection refused`, HTTP 503 errors, or timeouts even though the service works normally a few seconds later.

With a **supporting Docker Compose CLI**, **`docker compose up --wait`** allows `up` to wait until the project reaches **running or healthy** state per each service's status, rather than stopping at container creation/startup. In a stack with properly designed healthchecks, this is a very useful tool to reduce premature-execution errors. However, **`--wait` does not create healthchecks, verify all business logic, auto-fix unhealthy apps, or replace runtime retries**.

This lesson helps you check the **capabilities of the exact Compose CLI you are using**, apply `--wait` and `--wait-timeout` intentionally, compare against `depends_on`, practice on a multi-container stack, and design a fallback for CLIs that do not support the option yet.

## 1. Why doesn't up -d succeeding guarantee the app is ready?

Imagine a stack with `web`, `cache`, and `client`:

1. Docker creates the network, volume, and containers.
2. Container `web` starts a shell preparation process, so Nginx is not listening on port 80 yet.
3. Container `cache` starts Redis, which may need time to load data from its volume.
4. `docker compose up -d` finishes startup orchestration and returns control to the terminal.
5. The test suite hits `http://web:80` too early and fails.

At step 4, Compose did exactly what it was asked to do. The issue is that **container running** does not mean **application ready**.

```mermaid
sequenceDiagram
    participant CI as Script / CI
    participant Compose as Docker Compose
    participant Web as web
    participant Cache as cache
    CI->>Compose: up -d
    Compose->>Web: Start container
    Compose->>Cache: Start container
    Compose-->>CI: up command completes
    Note over Web,Cache: May still be initializing
    CI->>Web: Test HTTP immediately
    Web-->>CI: May get connection refused
    Note over Web,Cache: Healthcheck passes afterward
```

When using `up --wait` on a supporting Compose CLI, returning is gated behind a project status check. Specifically for services **with a healthcheck**, Compose waits until the check reports `healthy`.

## 2. First check whether your Compose CLI supports --wait

Do not assume every teammate's machine or CI runner has the same Compose version. Two common command styles exist:

- **`docker compose`**: syntax of the modern Docker Compose CLI/plugin (Compose V2).
- **`docker-compose`**: syntax of the standalone/legacy Compose tool that may still exist in some environments; never assume it supports every V2 option.

To verify the exact **CLI in use**, run:

```bash
docker compose version
docker compose up --help
```

In the help output of supporting Compose CLI versions, look for:

```text
--wait
--wait-timeout
```

Typically:

| Option | Role |
|---|---|
| `docker compose up --wait` | Waits for the project to reach `running` or `healthy` per service states; **implicitly enables detached mode**. |
| `docker compose up -d --wait` | Also uses the wait mechanism; specifies `-d` explicitly for script readability. |
| `docker compose up -d --wait --wait-timeout 90` | Caps the project wait step at roughly **90 seconds**. |
| `docker compose up -d` | Creates/starts containers in the background; **does not wait for all services to become healthy** via `--wait`. |

**Do not guess a minimum version number** and assume it holds on every machine: Compose packages may be distributed/packaged differently, and option support must be verified via `docker compose up --help` on the exact runner or workstation.

If the CLI reports `unknown flag: --wait` or help omits the option, do not keep retrying that command. Upgrade Compose per environment policy or use a **bounded readiness-polling workflow** as shown in section 7.

**Do not confuse `docker compose wait` with `docker compose up --wait`.** `docker compose wait` waits for **containers to stop**, not for services to reach readiness. Putting it into an HTTP/database readiness pipeline will hang the job until the container terminates.

## 3. What does up --wait actually wait for?

The Compose CLI distinguishes **container state** from **healthcheck state**:

| Service | Current state | With `up --wait` | Practical meaning |
|---|---|---|---|
| `web` with healthcheck | Container running, health `starting` | Normally keeps waiting. | No proof the HTTP endpoint responds yet. |
| `web` with healthcheck | Health `healthy` | Service satisfies wait condition. | Passed the exact healthcheck written. |
| `web` with healthcheck | Health `unhealthy` | Cannot be treated as ready. | Inspect healthcheck command, logs, and app state. |
| `client` without healthcheck | Container `running` | Running alone can satisfy the wait condition. | Does not prove the client connected to dependencies or finished work. |
| `cache` with Redis PING healthcheck | `healthy` | Satisfies wait condition per healthcheck. | Redis answers PING; does not guarantee all data, ACLs, or app tasks are valid. |
| Short-lived job | Exits after finishing | Do not blindly apply long-running service wait rules to one-off jobs. | Design job/migration handling and inspect exit code separately. |

**Practical rule:** When you want `--wait` to signify readiness for a service, **declare a healthcheck that actually measures what callers need**. If a service lacks a healthcheck, `--wait` can generally only rely on the container running.

### Different milestones

```mermaid
flowchart LR
    A["Create container"] --> B["Container running"]
    B --> C["App initializes"]
    C --> D["Healthcheck healthy"]
    D --> E["Business integration tests"]
    F["up -d"] -.-> B
    G["up --wait"] -.-> D
    H["Test runner"] -.-> E
```

This diagram is a conceptual model. For **services without a healthcheck**, `--wait` can finish right at `running`, without waiting for the `healthy` box. For services with a healthcheck, understand exactly what that check tests.

## 4. Complete lab: slow-starting Nginx, healthy Redis, and healthcheck-less Alpine

We build a three-service project to observe the differences clearly:

- **`web`**: Nginx intentionally sleeping **12 seconds** before starting the server; has an HTTP healthcheck.
- **`cache`**: Redis with AOF enabled, storing data in a named volume and having a `PING` healthcheck.
- **`client`**: Alpine running in the background and receiving service endpoints via env vars, **with no healthcheck** to show that `running` does not mean client functionality was verified.

All three sit on a shared `app_net` network so they reach each other via service DNS names. No need to publish Redis ports to the host. On the Docker host, only Nginx is published on loopback for convenience.

### 4.1. Create compose.yaml

Create a dedicated `wait-lab` directory and `compose.yaml` file:

```yaml
name: wait-lab

services:
  web:
    image: nginx:stable-alpine
    command:
      - /bin/sh
      - -c
      - "sleep 12; exec nginx -g 'daemon off;'"
    ports:
      - "127.0.0.1:${WEB_PORT:-8094}:80"
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/ || exit 1"]
      interval: 3s
      timeout: 2s
      retries: 10
      start_period: 15s
    networks:
      - app_net

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "PING"]
      interval: 5s
      timeout: 3s
      retries: 10
    networks:
      - app_net

  client:
    image: alpine:3.20
    command: ["sh", "-c", "while true; do sleep 3600; done"]
    environment:
      WEB_URL: http://web:80
      CACHE_HOST: cache
      CACHE_PORT: "6379"
    networks:
      - app_net

networks:
  app_net:

volumes:
  cache_data:
```

Key details to understand before running:

| Component | Effect |
|---|---|
| `sleep 12; exec nginx ...` | `web` container is `running` thanks to the shell, yet Nginx does not serve HTTP during the sleep. |
| `web.healthcheck` | Checks HTTP **inside the container** on port 80; returns exit code 0 on success. |
| `start_period: 15s` | Gives startup grace to the healthcheck; a passing check can mark it healthy right away during this window. |
| `cache.healthcheck` | Checks whether Redis answers `PING`; does not prove business logic handled all requests. |
| `client` has no healthcheck | `up --wait` cannot infer `client` successfully reached `web`/`cache` from `running` alone. |
| `cache_data:/data` | Named volume storing Redis AOF; persists independently of container lifecycle. |
| `127.0.0.1:8094:80` | Host calls port 8094; other containers use `web:80` on the network. |
| `WEB_URL`, `CACHE_HOST` | Client env vars show connecting by service name, without hard-coding IPs. |

**Note:** Redis in this lab configures no password and publishes no port. Use only in an isolated practice environment; real apps require credentials/secrets, network isolation, and proper access control. `WEB_PORT` uses Compose interpolation before container creation and can be changed if the host port is busy.

### 4.2. Validate config and prepare images

In the `wait-lab` directory:

```bash
docker compose version
docker compose up --help
docker compose config --quiet
docker compose config --services
docker compose pull
```

`docker compose pull` only stages images on Docker Engine without creating containers; pre-pulling keeps experiment timing from being skewed by download time. If `docker compose up --help` does not list `--wait`, jump to the **fallback** in section 7 instead of running commands with unsupported flags.

### 4.3. Launch with --wait

When the Compose CLI supports it:

```bash
docker compose up -d --wait --wait-timeout 90
```

Normally, the CLI will not return success from the wait step until:

- `web` finishes its startup delay and its HTTP healthcheck reaches `healthy`.
- `cache`'s healthcheck returns `healthy`.
- `client` is created/started and `running`; lacking a healthcheck, that is Compose's check level for this service.

**It does not always take exactly 12 seconds:** probe scheduling, container startup timing, image/cache state, and application response time all shift completion time. `--wait-timeout 90` sets a bound so scripts do not hang forever; it does not mean containers are guaranteed healthy after 90 seconds.

Then inspect:

```bash
docker compose ps --all
docker compose logs --timestamps --tail=50 web
docker compose logs --timestamps --tail=50 cache
```

`web` and `cache` should show `healthy` if both apps work properly. `client` only shows `running` because it defines no healthcheck.

### 4.4. Test from the client's actual vantage point

From the **`client` container**, test HTTP and inspect config vars:

```bash
docker compose exec client printenv WEB_URL
docker compose exec client wget -q -O /dev/null http://web:80
docker compose exec client printenv CACHE_HOST
```

`web:80` resolves on the Compose network without needing host port 8094. From the **Docker host**, test:

```bash
curl -I http://127.0.0.1:8094
```

Check Redis using the client inside the Redis image:

```bash
docker compose exec cache redis-cli PING
```

`PONG` confirms Redis answered `PING`. To test Redis connectivity **from the `client` container**, you need a Redis client tool or real app code there; HTTP `wget` cannot speak the Redis protocol.

**Important:** Running HTTP, Redis, and business checks **after** `up --wait` remains valuable. They test the actual path from client to dependency, going beyond local checks inside individual containers.

### 4.5. Compare against up -d without --wait

Tear down and bring the lab stack back up, keeping the named volume:

```bash
docker compose down
docker compose up -d
docker compose ps --all
```

Right after `up -d`, `web` can show running while health is `starting`, since Nginx is still waiting before listening on HTTP. Hitting `web:80` immediately at that moment can fail. Whether it fails depends on **host speed and check timing**; do not write tests asserting the first request must fail on every machine.

Once Nginx is actually ready:

```bash
docker compose exec client wget -q -O /dev/null http://web:80
docker compose ps --all
```

Compare the two runs: `up -d` starts without **performing `--wait`'s readiness gate**; `up -d --wait` adds that project-status gate.

## 5. Testing timeout: --wait cannot fix an unhealthy service

A key lesson is that **a wait flag cannot cure a broken healthcheck or failing app**. In the lab, you can deliberately edit `web`'s healthcheck to an always-failing command:

```yaml
  web:
    # Keep image, command, ports, networks unchanged...
    healthcheck:
      test: ["CMD-SHELL", "exit 1"]
      interval: 3s
      timeout: 2s
      retries: 10
      start_period: 15s
```

This is **just the replacement snippet inside `web`**, not a complete Compose file. With the modified config, run:

```bash
docker compose up -d --force-recreate --wait --wait-timeout 30
```

Because the healthcheck always exits 1, `web` cannot reach healthy; the wait fails (either by timeout or by detecting an unhealthy service, depending on Compose version and timing). **Do not rely on a single exact error message string**; check the command exit code and actual states/logs.

`--force-recreate` is used in the lab to ensure the container restarts with the updated spec. It disrupts open connections; do not overuse it on user-facing systems.

When the command fails:

```bash
docker compose ps --all
docker compose logs --timestamps --tail=100 web
```

Do not assume containers were removed just because `up --wait` failed; check `ps --all` and clean up deliberately per workflow. **Restore the HTTP healthcheck** from section 4 and run again:

```bash
docker compose up -d --wait --wait-timeout 90
```

If you edit config or images and the app does not reflect changes as expected, check whether Compose recreated that service. For Compose-recognized changes, `up -d` recreates containers; `docker compose restart` alone does not pick up every Compose YAML edit.

## 6. Comparing up --wait, depends_on, restart, and compose wait

These related mechanisms **cannot substitute for one another**:

| Mechanism | Purpose | Limitations |
|---|---|---|
| `docker compose up -d` | Creates/starts service containers in the background. | Does not wait for all apps to be ready. |
| `docker compose up -d --wait` | Waits for project services to reach running/healthy when CLI supports it. | Services without healthchecks may only need running; does not test business logic. |
| `depends_on: [cache]` | Orders dependency startup before dependent. | Equivalent to `service_started`; does not wait for health by default. |
| `depends_on: cache: condition: service_healthy` | Waits for a **specific dependency** to become healthy before starting dependent. | Startup-only relation; does not continuously monitor every service's health. |
| Service-level `restart: unless-stopped` | Docker Engine may restart the container when main process exits per policy. | **Does not auto-restart** merely because healthcheck turns unhealthy. |
| `docker compose restart SERVICE` | Restarts an existing service container. | Does not reload changed env/mounts/config like a recreate. |
| `docker compose wait` | Waits for a service's container to **stop**. | **Not** a flag for waiting until an app is healthy. |

### When should up --wait and depends_on: service_healthy be used together?

Example where an API must start only after the database is healthy:

```yaml
services:
  db:
    image: postgres:16-alpine
    # Real projects need full DB config and healthcheck.

  api:
    image: example.invalid/team/api:dev  # Placeholder image for illustration
    depends_on:
      db:
        condition: service_healthy
```

This is only a **syntax sketch**, not a runnable file: the API image is a placeholder and DB lacks environment, secrets, and a concrete healthcheck.

`depends_on: condition: service_healthy` makes **the API wait on one dependency** during Compose startup. `up --wait` gates when **the entire project** returns to the caller. In a real project, you often want both: the API only starts after the database is healthy, and the pipeline only starts integration tests once all healthchecked services meet criteria.

### up --wait does not auto-restart unhealthy containers

Docker can report a container **running (unhealthy)**. That does not mean the main process exited. Common restart policies such as `always` or `unless-stopped` primarily handle container stops/main-process exits per Docker Engine rules, and **do not auto-trigger restarts solely because a healthcheck fails**.

If a healthcheck always fails due to a wrong endpoint or missing secret, adding a restart policy will not fix the cause. Read logs, verify commands/credentials, and fix the application or healthcheck.

## 7. Fallback when the Compose CLI lacks --wait

On older CI runners or dev machines, `docker compose up --help` may not list `--wait`. In that case:

1. Run `docker compose up -d` to launch the stack.
2. **Check readiness yourself** with a test reflecting the flow your tests will run.
3. Enforce a **timeout or maximum attempts**, never an infinite loop.
4. On expiration, print `ps` and `logs` for diagnosis and return a failure exit code to the pipeline.
5. Ensure cleanup always runs in CI's `finally`/`after_script` block.

### 7.1. Bash example for Linux, macOS, or Bash runners

Assuming the lab from section 4 and **Bash**:

```bash
docker compose up -d

ready=0
for attempt in $(seq 1 30); do
  if docker compose exec -T client wget -q -O /dev/null http://web:80 \
     && docker compose exec -T cache redis-cli PING >/dev/null; then
    ready=1
    break
  fi

  echo "Stack not ready, attempt $attempt/30"
  sleep 2
done

if [ "$ready" -ne 1 ]; then
  echo "Readiness timeout" >&2
  docker compose ps --all
  docker compose logs --tail=100 web cache client
  exit 1
fi

echo "Stack ready for integration tests"
```

This check runs **from the `client` container** to Nginx and checks Redis. It tests the real path better than a fixed 30-second `sleep`. `exec -T` disables pseudo-TTY allocation, which helps in CI.

The loop makes up to 30 attempts with 2-second delays **in addition to** command execution times. If a hard deadline is needed, also set timeouts on each check request/command; never assume "30 × 2 seconds" is an exact maximum wall time across all environments.

### 7.2. PowerShell example on Windows

If the runner uses **PowerShell**, do not copy the Bash loop verbatim:

```powershell
docker compose up -d

$ready = $false
for ($attempt = 1; $attempt -le 30; $attempt++) {
    docker compose exec -T client wget -q -O /dev/null http://web:80 *> $null
    $webOk = $LASTEXITCODE -eq 0

    docker compose exec -T cache redis-cli PING *> $null
    $cacheOk = $LASTEXITCODE -eq 0

    if ($webOk -and $cacheOk) {
        $ready = $true
        break
    }

    Start-Sleep -Seconds 2
}

if (-not $ready) {
    docker compose ps --all
    docker compose logs --tail=100 web cache client
    throw "Stack readiness timeout"
}
```

This is logically equivalent; real CI environments must hook cleanup into their `after`/`finally` mechanism rather than expecting `down` to run after a script throws/exits.

### 7.3. What if the test suite cannot run inside a container?

A test runner running **on the host** can test the published port:

```bash
curl --fail --silent --show-error http://127.0.0.1:8094/
```

However, it **does not directly prove** internal services like Redis are reachable from the API container. Conversely, calling `web:80` from `client` does not prove a host's external firewall/LAN route works. Place readiness probes along the **exact network path** the real system or tests will use.

**Core fallback point:** use bounded, meaningful checks—never substitute `docker compose wait` for `up --wait`, and never slap `sleep 60` in as a cure-all.

## 8. Using up --wait in CI for integration test stacks

A sound sequence once the runner is confirmed to support `--wait`:

```bash
docker compose -p ci-example -f compose.yaml config --quiet
docker compose -p ci-example -f compose.yaml up -d --wait --wait-timeout 90
docker compose -p ci-example -f compose.yaml ps --all

# Project's real test suite runs here.
docker compose -p ci-example -f compose.yaml exec -T client wget -q -O /dev/null http://web:80

# CI must guarantee cleanup runs even if a step above fails.
docker compose -p ci-example -f compose.yaml down
```

Here `ci-example` is just an illustrative project name. When multiple jobs run concurrently on the same Engine, generate a **unique project name per job** and reuse **the exact same `-p`, `-f`, profiles, and env vars** across up, testing, logs, and down. Otherwise jobs can collide on ports/volumes or tear down the wrong project.

**A `down` command at the end of a Bash snippet is not guaranteed to run when a test command fails** if the shell/runner aborts immediately. In real CI, place cleanup in `finally`, `after_script`, or job teardown configured to run even on test failure.

To avoid publishing host ports across parallel jobs, run the test suite inside a container on the same Compose network and call services by DNS name. For pipelines needing host port access, assign per-job ports or use dynamic port allocation and look them up with `docker compose port`.

### Protecting data and secrets in tests

- Redis/PostgreSQL needing persistent data across recreations should use **named volumes**, not the container's writable layer.
- `docker compose down` preserves named volumes by default; only add `--volumes` if test data is genuinely disposable and you have verified the exact project.
- Runtime secrets (database passwords, API tokens) must come from a secure secret store/file; **`--wait` does not validate whether secrets are right** unless the healthcheck itself exercises them.
- Never print passwords/tokens in healthchecks, URLs, public `docker compose config`, or pipeline logs.
- When a healthcheck fails due to config/credentials, inspect logs carefully and avoid "fixing" it by deleting the healthcheck so tests pass.

## 9. Diagnosing slow, timed-out, or failing up --wait

Basic diagnostic command set:

```bash
docker compose version
docker compose up --help
docker compose config --quiet
docker compose ps --all
docker compose logs --timestamps --tail=100 web
docker compose logs --timestamps --tail=100 cache
docker compose logs --timestamps --tail=100 client
```

To inspect specific healthcheck state, run:

```bash
docker compose ps -q web
```

Grab the real container ID from that command, then replace `WEB_CONTAINER_ID` below with that ID:

```bash
docker inspect --format '{{json .State.Health}}' WEB_CONTAINER_ID
```

Do not hard-code container names because project names and naming formats can differ across environments. Healthcheck output can contain probe stdout/stderr; never put secrets inside healthcheck commands.

### Symptom inference table

| Symptom | Possibilities to check | Resolution |
|---|---|---|
| `unknown flag: --wait` | CLI does not support the flag. | Check `up --help`, upgrade if allowed, or use bounded polling fallback. |
| `up -d` succeeds yet `web` stays `starting` | Container running while Nginx not ready yet. | Read healthcheck, logs, and test HTTP after startup. |
| `up --wait` times out | Healthcheck not passing, slow dependency, mount/secret error, or timeout too short. | Inspect `ps --all`, `logs`, and actual healthcheck; do not just raise timeout endlessly. |
| `web` is `unhealthy` | HTTP probe failing, Nginx not listening, or bad config. | Check command, internal port, logs, and probe exit code. |
| `client` running yet client tests still fail | No healthcheck on client; `--wait` only sees container running. | Run tests/healthchecks covering client-to-dependency flow. |
| Redis healthy yet API tests fail | Redis PING does not verify all auth/data/permissions or test needs another service. | Inspect dependencies and business logic needed by API. |
| `--wait` succeeds then service crashes later | `--wait` is only a startup gate, not continuous monitoring. | Check restart policy, logs, metrics, and retry design. |
| `docker compose wait` does not return | Waiting for containers to **stop**, not become healthy. | Use `up --wait` if available, or readiness polling. |
| CI runs two stacks and hits bind port error | Both publish the same host port despite different project names. | Allocate separate ports or test internally via Compose network. |

### Evaluate the healthcheck before raising wait-timeout

Healthcheck parameters:

```yaml
healthcheck:
  test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/ || exit 1"]
  interval: 3s
  timeout: 2s
  retries: 10
  start_period: 15s
```

- **`test`**: must return exit code 0 on pass and non-zero on failure.
- **`interval`**: normal spacing between probe runs.
- **`timeout`**: deadline for **one probe run**.
- **`retries`**: consecutive failures used to evaluate unhealthy per healthcheck rules.
- **`start_period`**: startup phase treated specially for failures; **not a mandatory delay before healthy**.

If Nginx listens slowly yet normally, an appropriate `start_period`/timeout prevents false unhealthy. However, if the app uses the wrong port or lacks a secret, increasing `--wait-timeout` merely prolongs the wait before failing.

## 10. Key limitations and how to avoid misconceptions

### 10.1. up --wait does not replace depends_on

`depends_on` describes **startup ordering and conditions between services**. `up --wait` describes **when the `up` command returns to the caller**. If the API must wait for the DB to become healthy before starting, declare `depends_on: condition: service_healthy`. If a CI script must wait for the whole project to satisfy running/healthy criteria, use `up --wait` where supported. The two work together—do not mistake them for the same thing.

### 10.2. up --wait does not mean "tests passed"

A `redis-cli PING` healthcheck does not prove data was migrated, users have access rights, TLS is valid, or the API fulfills business requirements. After waiting, you still must run **real integration tests** with assertions, timeouts, and failure logging.

### 10.3. up --wait does not recover unhealthy services

`--wait` does not restart, recreate, rollback, or replace unhealthy containers. Normal restart policies do not auto-restart solely because a healthcheck is unhealthy either. Investigate the cause of healthcheck failures, process exits, mount/volume permissions, networking, secrets, and app config.

### 10.4. up --wait is not continuous monitoring

After the command returns, a service can lose connectivity at any time. Applications must implement timeouts, reconnect/retry logic, recovery strategies, and appropriate monitoring. Service-name DNS avoids hard-coded IPs across container recreations, yet existing TCP connections can still break.

### 10.5. up --wait only applies to the exact Compose project/context

Results depend on the **Docker Engine**, project name, Compose files, profiles, and environment variables of that invocation. If a pipeline passes `-p ci-123` on `up` yet omits `-p` during checks/logs/down, it may inspect a different project. Before cleanup or state edits, verify the context and apply the exact same parameters.

## 11. Self-check practice exercises

**Exercise 1 — Checking CLI capabilities.** On your practice machine, which two commands confirm your Compose CLI supports `up --wait` and `--wait-timeout`? If the CLI returns `unknown flag`, what should you do instead of forcing it?

**Exercise 2 — Distinguishing running and healthy.** Why can `web` in the lab be `running` during `sleep 12` even before HTTP answers? What does `up --wait` wait for when a healthcheck is configured?

**Exercise 3 — Services without healthchecks.** `client` is running yet HTTP from `client` has not been verified. Why can't `up --wait` confirm `client → web` connectivity on its own? What check would you add?

**Exercise 4 — Wait timeout limits.** Compare `up -d`, `up -d --wait`, and `up -d --wait --wait-timeout 90`. Which flag caps the wait step? Does it replace timeouts on individual HTTP requests?

**Exercise 5 — Testing a failing healthcheck.** Change `web.healthcheck.test` to `exit 1`, run with `--wait-timeout 30`, and observe the outcome. Why doesn't increasing timeout fix an always-failing healthcheck?

**Exercise 6 — Distinguishing similarly named commands.** Explain why `docker compose wait` is not an alternative way to wait for `web` to become healthy. How does `depends_on: condition: service_healthy` differ in scope from `up --wait`?

**Exercise 7 — Choosing readiness probes.** Redis `PING` succeeds yet an integration test on data access permissions fails. How would you add a business test, and why shouldn't the healthcheck become a heavy end-to-end test?

**Exercise 8 — Older CLIs and fallbacks.** For environments lacking `--wait`, describe a polling loop with max attempts, per-request timeouts, diagnostic logs, and cleanup on failure. Why is a fixed `sleep 60` poorly suited?

**Exercise 9 — Concurrent CI.** Two jobs share the same Docker Engine with different project names, yet both publish host port 8094. Why do they still collide? How can integration tests use service DNS on the network without publishing host ports?

**Exercise 10 — Redis data and cleanup.** Write a key to Redis, run `down` then `up -d --wait`, and read it back. Why does the key remain when AOF/volumes work properly? What is the consequence of `down --volumes`?

**Exercise 11 — Unhealthy and restart.** `web` stays running while health reports unhealthy. Why doesn't adding `restart: unless-stopped` guarantee it restarts on healthcheck failure? Which information layers should you inspect?

### Finishing the lab

When done, in the **exact project directory and project**:

```bash
docker compose down
```

By default `down` removes containers and networks managed by Compose while **preserving the `cache_data` named volume**. Only delete volumes intentionally when certain test data is disposable; never use `--volumes` as a remedy for healthcheck errors.

## 12. Key takeaways

- **`docker compose up --wait`** (and `--wait-timeout`) should only be used when the **running Compose CLI actually supports them**; verify with `docker compose version` and `docker compose up --help`.
- **`up --wait` waits for services to become running or healthy** per config; for services **with healthchecks**, it helps wait for healthy; without a healthcheck, running can suffice.
- **`up -d`, `depends_on`, `up --wait`, and `docker compose wait` have distinct meanings**. In particular, `docker compose wait` waits for containers to stop, not readiness.
- **`--wait-timeout` caps the wait step without fixing unhealthy services**. On failure, inspect `ps`, `logs`, healthchecks, and exit codes.
- **Technical readiness does not replace business tests or runtime resilience**. Use meaningful healthchecks, retries/reconnects, proper secrets/volumes, and reliable CI cleanup.
