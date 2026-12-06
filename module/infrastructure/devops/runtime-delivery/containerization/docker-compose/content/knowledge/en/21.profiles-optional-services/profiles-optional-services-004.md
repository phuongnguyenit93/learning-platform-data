# Profiles and Optional Services

## Distinguishing Unprofiled Services from Optional Services

A Docker Compose project typically has required services such as **API, database, or Redis** and services only needed in certain situations such as **diagnostic tools, administrative UIs, smoke test tasks, or sample data generators**. If every service starts each time **docker compose up** runs, the stack wastes resources, increases the access surface, and makes local or CI execution harder to predict.

Docker Compose addresses that need with the **profiles** attribute under each service. The core rules are:

- **Services without profiles declared** belong to the default activated model. With a **docker compose up -d** command that does not target a specific service and enables no extra profiles, services of this kind are started.
- **Services with profiles declared** are profile-optional services. If no matching profile is activated, they **do not join the default startup service set**.
- A profiled service can still be **run when explicitly targeted on the CLI**, even if the corresponding profile has not been activated. Explicit targeting **does not automatically start all other services sharing the same profile**.

This lesson belongs to the **Profiles and Optional Services** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The module's goal is to use Docker Compose to declare and operate multi-container stacks with services, networks, volumes, environment variables, healthchecks, dependencies, and secrets, thereby reproducing development/integration testing environments and troubleshooting incidents. In this lesson, we focus on **classifying default and optional services**, activating profiles properly, checking dependencies, and avoiding confusing profiles with environments or security mechanisms.

### 1. Learning Objectives

After this lesson, you will be able to:

1. Inspect **services.<service>.profiles** to identify default vs. optional services.
2. Predict which services are selected when running **docker compose up -d** with no profiles enabled.
3. Activate optional services using **--profile** or **COMPOSE_PROFILES**.
4. Understand what declaring **multiple profiles on the same service** means: matching just **one** profile is enough.
5. Explain why **explicitly targeting a single profiled service** does **not automatically run other services in the same profile**.
6. Distinguish profile activation from **depends_on**, healthchecks, networks, and service-targeted commands.
7. Operate a lab with **API + Redis** by default, optional **inspector/trace_helper**, and a profiled **smoke test**.
8. Verify results using **docker compose config --profiles**, **ps -a**, **logs**, and live commands inside containers.
9. Detect flawed dependency designs where a required service depends on a service filtered out of the model by a profile.
10. Use profiles safely across local, CI, and production environments without relying on profiles as an access control measure.

### 2. Profiles Change Which Services Are Selected, Not How Networking Works

Simple example:

~~~yaml
services:
  api:
    image: example/api:dev

  cache:
    image: redis:7-alpine

  inspector:
    image: python:3.12-slim
    profiles:
      - tools
~~~

With this configuration:

| Service | Has `profiles` field? | On default `up` | When `tools` is activated |
|---|---|---|---|
| **api** | No | Selected | Still selected |
| **cache** | No | Selected | Still selected |
| **inspector** | **tools** | Not selected | Selected |

From this, you can draw three key conclusions:

**First:** Default services **do not need** `profiles: []` to indicate they are default; simply omit the **profiles** property.

**Second:** Enabling **tools** does not turn off **api/cache**. Profiles add matching services into the active model; they do not create a separate Compose project by default.

**Third:** Profiles do not create isolated networks, change ports, or alter images. When enabled, `inspector` still needs the right network, environment variables, and paths to reach the API; the name **tools** grants no special privileges or network connectivity.

**Distinguishing "enabled in the model" from "running":** A service without a profile is always present in the default set, yet **docker compose up -d api** called with a target service will not necessarily run every other default service; it mainly runs the target service and required dependencies. Therefore, saying "default services always run" is inaccurate without specifying command context.

### 3. Where Are Profiles Declared?

Compose profiles are declared **under each service**, as a list:

~~~yaml
services:
  api:
    image: example/api:dev

  debug_shell:
    image: python:3.12-slim
    profiles:
      - tools

  smoke:
    image: python:3.12-slim
    profiles:
      - qa
~~~

Adding an arbitrary top-level block has no equivalent meaning:

~~~yaml
# Incorrect way to express intent; does not assign profiles to services.
profiles:
  tools:
    - debug_shell
~~~

Attach the `profiles` list directly to each service. One profile can be shared across multiple services. Profile names should be simple, such as **tools**, **qa**, **observability**, **loadtest**; follow valid Compose naming rules and avoid spaces or special characters that are awkward on the CLI.

**Do not confuse singular and plural:** the Compose field is **profiles**, not **profile**. Validate schema with **docker compose config --quiet** to catch invalid keys.

### 4. Three Ways to Activate Optional Services

#### 4.1. Activating via CLI `--profile`

~~~bash
docker compose --profile tools up -d
~~~

The command above selects services without profiles alongside all services whose `profiles` list contains **tools**, then applies `up` to the activated model.

Activating multiple profiles:

~~~bash
docker compose --profile tools --profile qa up -d
~~~

With plugins supporting wildcard profiles:

~~~bash
docker compose --profile "*" up -d
~~~

Quotes around **"*"** prevent certain shells from expanding the wildcard into filenames. Only enable all profiles when you know what every optional service does; some profiles may contain one-off jobs, load tests, or resource-heavy tools.

**Easy command order to remember:** **docker compose --profile tools up -d**, where **--profile** is a Compose CLI option placed before the **up** subcommand.

#### 4.2. Activating via `COMPOSE_PROFILES`

On POSIX-compatible shells, you can use:

~~~bash
COMPOSE_PROFILES=tools docker compose up -d
COMPOSE_PROFILES=tools,qa docker compose config --profiles
~~~

On the second line, the two profiles are separated by a **comma**, not the colon used in some **COMPOSE_FILE** cases.

In PowerShell, for example:

~~~powershell
$env:COMPOSE_PROFILES = "tools,qa"
docker compose up -d
Remove-Item Env:COMPOSE_PROFILES
~~~

Clearing the variable after the lab prevents subsequent Compose commands from being affected unexpectedly. Compose can read CLI configuration variables from the shell environment or a **.env** file according to its rules, so **omitting `--profile` on a command does not guarantee all profiles are off** if **COMPOSE_PROFILES** is set.

Example **.env** content used intentionally in a project:

~~~dotenv
COMPOSE_PROFILES=tools
~~~

This file can cause `tools` to be enabled in Compose commands run from that context. Do not confuse it with **services.api.env_file**, because **env_file** supplies variables to the container process, not as the primary mechanism for selecting profiles in the Compose CLI.

#### 4.3. Explicitly Targeting a Profiled Service

~~~bash
docker compose up -d debug_shell
~~~

When **debug_shell** is explicitly targeted, Compose can activate the profile for **the target service itself** in order to run it, even if you did not pass **--profile tools**.

However, suppose there is also an **inspector** service using the `tools` profile: targeting **debug_shell** **does not turn into "run every service with the tools profile."** Compose selects the target service and the dependencies it needs; other services sharing only the profile label are not automatically started.

This is a crucial exception to the rule "profiled services are excluded from default `up`." The exception applies **only when the user actively targets a service**, not as a mechanism turning every service in the same profile into a default service.

### 5. Multiple Profiles on One Service: OR Logic

A service can declare:

~~~yaml
services:
  inspector:
    image: python:3.12-slim
    profiles:
      - tools
      - qa
~~~

**`inspector` is activated if `tools` or `qa` is enabled**; both do not need to be enabled. Expressed logically:

~~~text
enabled(inspector)
  = profile "tools" is active
    OR profile "qa" is active
    OR inspector is explicitly targeted by an appropriate operation
~~~

A common misconception is thinking **profiles: [tools, qa]** means it only runs when **tools AND qa** are enabled together. It is not an AND expression.

In real systems, an inspector is useful both when developers debug (**tools**) and when pipelines run integration tests (**qa**). Still, confirm that running `inspector` in QA does not expose secrets or create unintended endpoints.

### 6. Decision Flowchart for Whether a Service Is Selected

~~~mermaid
flowchart TD
    Start["Inspect a service in compose.yaml"] --> Default{"Does it declare profiles?"}
    Default -->|"No"| Base["Enabled in the default model"]
    Default -->|"Yes"| Target{"Is it explicitly targeted?"}
    Target -->|"Yes"| Explicit["Can run target service and dependencies"]
    Target -->|"No"| Active{"Is at least one of its profiles enabled?"}
    Active -->|"Yes"| Opt["Selected by profile"]
    Active -->|"No"| Skip["Excluded from default up set"]
    Base --> Up["Apply according to subcommand/targets"]
    Explicit --> Up
    Opt --> Up
~~~

The **active profile set** is an input to Compose; it can come from **--profile**, **COMPOSE_PROFILES**, or command context. The **set of services to create** is further influenced by explicitly named target services and **depends_on**.

Therefore, when debugging, ask separately:

1. Which profiles are active?
2. Does the command specify a target service name?
3. What dependencies does the service have?
4. Which containers already exist from previous runs?

Simply answering "tools is enabled" is not enough to conclude that every container in the project is running.

### 7. How Do Profiles Interact with `depends_on`?

A sound design: optional services depend on default services.

~~~yaml
services:
  cache:
    image: redis:7-alpine

  api:
    image: example/api:dev
    depends_on:
      - cache

  inspector:
    image: python:3.12-slim
    profiles:
      - tools
    depends_on:
      - api
~~~

- **docker compose up -d** does not activate `inspector`, yet still runs `api` and `cache`.
- **docker compose --profile tools up -d** selects `inspector` and the default services; dependency relationships are resolved.
- **docker compose up -d inspector** targets `inspector` and can start its **api/cache** dependencies according to the graph.

Situation to avoid: **a required service depends on an optional service**.

~~~yaml
# Illustrates a risky configuration only; not used in the main lab.
services:
  api:
    image: example/api:dev
    depends_on:
      - debug_helper

  debug_helper:
    image: python:3.12-slim
    profiles:
      - tools
~~~

When **tools** is not enabled, **debug_helper** is absent from the default model, yet `api` requires it. This can cause Compose to report an **invalid** dependency model. Do not assume **depends_on** always enables every missing profile automatically to rescue the configuration.

The usual fix is to **reverse the dependency**: the optional tool itself depends on the API. If the dependency is truly mandatory for core functionality, consider removing `profiles` from that dependency. For optional services depending on other optional services, ensure **active profiles and dependency conditions form a valid graph**. Do not rely on profile names as an automatic topology fixer.

**Startup ordering:** Short-form **depends_on** usually manages only start order. When real readiness is needed, use a healthcheck on the dependency along with **condition: service_healthy**. **Profiles decide who gets selected**, while **depends_on** decides dependency relationships within the selected set; the two mechanisms do not replace each other.

### 8. Complete Lab: Two Default Services and Three Optional Services

We create the **compose-profiles-lab** project with five services:

| Service | Role | Profiles | Type |
|---|---|---|---|
| **cache** | Redis with named volume and healthcheck | None | Default |
| **api** | Self-built HTTP API calling Redis, with healthcheck | None | Default |
| **inspector** | Python container used to inspect API/Redis | **tools**, **qa** | Optional; OR between both profiles |
| **trace_helper** | Long-lived Python container for observing DNS/connectivity | **tools** | Optional |
| **smoke** | One-shot Python job checking API then exiting 0/1 | **qa** | Optional |

We will run **default up**, then enable `tools`, `qa`, and test **explicitly targeting `inspector`**. Profile names do not make Docker create separate networks; any running service joins the project's default network when no custom network is declared.

#### 8.1. Preparation

You need a running Docker Engine and modern Docker Compose v2 plugin, an editor, a terminal, and network access the first time to pull images. Host TCP **8080** must be free; if occupied, change the **HOST_PORT** part of **api.ports** in the lab.

~~~bash
docker version
docker compose version
docker info
~~~

Create the directory:

~~~text
compose-profiles-lab/
├── compose.yaml
└── api/
    ├── Dockerfile
    ├── .dockerignore
    └── app.py
~~~

All **docker compose** commands below run **from the `compose-profiles-lab` directory**. To prevent profile results from changing unintentionally, verify before starting that no **COMPOSE_PROFILES** variable is set in your shell or a project **.env**. The lab does not need a `.env` file.

#### 8.2. Creating an API That Checks Redis

Contents of **api/app.py**:

~~~python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


CACHE_HOST = os.environ.get("CACHE_HOST", "cache")
CACHE_PORT = int(os.environ.get("CACHE_PORT", "6379"))


def redis_ping():
    try:
        with socket.create_connection((CACHE_HOST, CACHE_PORT), timeout=2) as conn:
            conn.settimeout(2)
            conn.sendall(b"*1\r\n$4\r\nPING\r\n")
            return conn.recv(64).startswith(b"+PONG\r\n")
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/health"):
            self.send_error(404, "Not Found")
            return

        ok = redis_ping()
        payload = (
            {"status": "ok" if ok else "unhealthy"}
            if self.path == "/health"
            else {
                "service": "api",
                "cache_host": CACHE_HOST,
                "redis_ok": ok,
            }
        )

        body = json.dumps(payload).encode("utf-8")
        self.send_response(200 if ok else 503)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    print("API listening at 0.0.0.0:8000", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

The API returns HTTP 200 when Redis replies `PONG` and 503 otherwise. This lets the healthcheck test a more meaningful condition than merely checking whether the Python process is alive. Still, **Redis PING does not prove every business operation succeeds**. The JSON payloads in this lesson contain no secrets; never expose real environment variables or tokens on debug endpoints.

Create **api/Dockerfile**:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY app.py .

EXPOSE 8000
CMD ["python", "-u", "app.py"]
~~~

Create **api/.dockerignore**:

~~~text
.git/
__pycache__/
*.pyc
.venv/
.env
secrets/
~~~

The API listens on **0.0.0.0:8000 inside the container**, while Compose publishes only the host loopback **127.0.0.1:8080** to limit access from other host interfaces in the lab. Redis publishes no host port; the API still reaches **cache:6379** via service DNS on the Compose network.

#### 8.3. Creating `compose.yaml`

~~~yaml
name: compose-profiles-lab

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s

  api:
    build:
      context: ./api
    environment:
      CACHE_HOST: cache
      CACHE_PORT: "6379"
    ports:
      - "127.0.0.1:8080:8000"
    depends_on:
      cache:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s

  inspector:
    image: python:3.12-slim
    command: ["python", "-u", "-c", "import time; time.sleep(3600)"]
    profiles:
      - tools
      - qa
    depends_on:
      api:
        condition: service_healthy

  trace_helper:
    image: python:3.12-slim
    command: ["python", "-u", "-c", "import time; time.sleep(3600)"]
    profiles:
      - tools

  smoke:
    image: python:3.12-slim
    profiles:
      - qa
    depends_on:
      api:
        condition: service_healthy
    command:
      - python
      - -u
      - -c
      - |
        import json
        import urllib.request

        with urllib.request.urlopen("http://api:8000/", timeout=3) as response:
            payload = json.load(response)
            assert response.status == 200
            assert payload["redis_ok"] is True
            print("SMOKE PASS: api and Redis are reachable", flush=True)

volumes:
  redis_data:
~~~

**Configuration explanation:**

- **api/cache** have no **profiles**, so they are selected on default **docker compose up -d**.
- **inspector** has **two profiles: tools and qa**. Enabling **either one** is enough for `inspector` to participate.
- **trace_helper** only has **tools**. Enabling `qa` does not run `trace_helper`.
- **smoke** only has **qa**, running once to check HTTP and exiting successfully if API/Redis work.
- Optional services have no **ports**; they call the API via **api:8000** on the internal network.
- **depends_on: api: service_healthy** in `inspector`/`smoke` ensures Compose waits for the API to become healthy during initialization within the applicable dependency context.
- **redis_data** preserves Redis data across normal recreate/`down`. **This persistence is not a backup.**

Both `inspector` and `trace_helper` intentionally use **sleep(3600)** so they stay alive long enough for experimentation. In production, do not use sleep-only containers as a monitoring system; replace them with real purpose-built tools with appropriate resource limits and security. After roughly an hour, sleep containers may exit on their own; if you need to continue testing, restart the optional service.

The `smoke` service is a **one-shot job**, so upon completion it can show **Exited (0)** in **docker compose ps -a** rather than running. **Exited (0) for a successful test job does not mean the job failed.**

### 9. Experiment A: Running Without Profiles

Ensure no `COMPOSE_PROFILES` is active, then inspect the configuration and declared profiles:

~~~bash
docker compose config --quiet
docker compose config --profiles
~~~

**config --profiles** lists the profile names in the model; for the lab, expect **tools** and **qa**. **Listing available profiles does not mean those profiles are enabled.**

Default startup:

~~~bash
docker compose up -d --build
docker compose ps -a
docker compose logs --tail=30 api cache
~~~

After API/Redis are healthy:

~~~bash
curl http://127.0.0.1:8080/
curl http://127.0.0.1:8080/health
~~~

In PowerShell, if **curl** is an alias for something else, use **curl.exe**.

Example response:

~~~json
{
  "service": "api",
  "cache_host": "cache",
  "redis_ok": true
}
~~~

**Expected on first run from a clean project:** Containers exist for **api** and **cache**; **inspector**, **trace_helper**, and **smoke** are not created merely because they exist in the YAML file.

Do not deduce runtime state by counting the service list printed by **docker compose config --services**: that command describes services in the model for the CLI version's options/profiles, **it does not confirm which containers have been created**. Operational evidence comes from **docker compose ps -a** and live container checks.

**Emphasis:** Even though `inspector` is not running, the API still reaches Redis. Profiles do not remove required dependencies between two default services.

### 10. Experiment B: Enabling Only `tools`

Continuing on the project running in default mode:

~~~bash
docker compose --profile tools up -d
docker compose --profile tools ps -a
~~~

Expected:

| Service | When `tools` is enabled | Reason |
|---|---|---|
| **cache** | Running | No profile attached |
| **api** | Running | No profile attached |
| **inspector** | Running | Contains **tools** in `profiles` list |
| **trace_helper** | Running | Contains **tools** |
| **smoke** | Not started automatically | Only tagged **qa** |

Verify directly from `inspector`, without needing to install `curl` since Python's standard library includes `urllib`:

~~~bash
docker compose --profile tools exec inspector python -c "import urllib.request; print(urllib.request.urlopen('http://api:8000/', timeout=3).read().decode())"
~~~

And from `trace_helper`:

~~~bash
docker compose --profile tools exec trace_helper python -c "import socket; print(socket.gethostbyname('api'))"
~~~

If both succeed, you have proven that optional services selected by a profile **still use the project's network/DNS**, rather than being moved into a separate network named `tools`.

**Do not misunderstand:** The command with **--profile tools** activated every service tagged `tools` in the model. This differs from explicitly targeting `inspector` in the next experiment.

### 11. Experiment C: Targeting One Service Without Enabling Every Service in the Same Profile

For a controlled comparison, stop the lab project after Experiment B. Since this lab has both `tools` and `qa`, use the full profile set in the cleanup command:

~~~bash
docker compose --profile tools --profile qa down
~~~

By default, **down** preserves the **redis_data** named volume. Do not add **-v** if you want to keep data. Note that when changing profile sets, optional containers created in a previous run **do not necessarily disappear automatically** just because a later command does not enable them; therefore, reset deliberately before comparing states from a clean project.

Now, **without enabling `--profile`**, target `inspector`:

~~~bash
docker compose up -d --build inspector
docker compose --profile tools --profile qa ps -a
~~~

Expected:

- **inspector** is created because you **explicitly targeted it**, even though it has profiles **tools, qa**.
- **api** and **cache** are started via the **depends_on** of `inspector` and `api`.
- **trace_helper** **does not start automatically**, even though it also has `tools`.
- **smoke** **does not start automatically**, even though it also has `qa`.

This is the core distinction: **targeting `inspector` is not equivalent to running `--profile tools --profile qa up`**. In a targeting command, Compose can enable the profile of the targeted service to select it, yet **does not pull every peer sharing the same profile** into the running service set.

Verify `inspector`:

~~~bash
docker compose --profile tools exec inspector python -c "import urllib.request; print(urllib.request.urlopen('http://api:8000/health', timeout=3).status)"
~~~

Expect HTTP status **200** once API and cache are healthy.

**Warning about dependencies:** If `inspector` depends on another service that is excluded because of an inactive profile, the model may be invalid. In this lab, `inspector` depends only on unprofiled **api**, so the targeting command has a valid dependency graph.

### 12. Experiment D: Enabling `qa` and Running a One-Shot Smoke Test

Reset again for clear observation:

~~~bash
docker compose --profile tools --profile qa down
~~~

Enable `qa`:

~~~bash
docker compose --profile qa up -d --build
docker compose --profile qa ps -a
docker compose --profile qa logs --tail=30 smoke
~~~

Expected:

| Service | Typical result when `qa` is enabled |
|---|---|
| **cache** | Running/healthy |
| **api** | Running/healthy |
| **inspector** | Running: has **qa** in its `profiles` list |
| **smoke** | Runs once, then **Exited (0)** if PASS |
| **trace_helper** | Not selected because it only has `tools` |

Expected `smoke` log contains:

~~~text
SMOKE PASS: api and Redis are reachable
~~~

If the job returns a non-zero exit code, inspect **docker compose logs smoke**, API and Redis status, healthchecks, and internal DNS. **Do not claim PASS merely because `up` finished**; verify the smoke job's exit status and actual output message.

To run `smoke` on demand by itself instead of enabling the `qa` profile for the entire project, use a service-targeted command:

~~~bash
docker compose run --rm smoke
~~~

When explicitly targeting **smoke**, Compose allows running that service even without **--profile qa**, and evaluates `smoke`'s dependencies. **run --rm** creates a one-off container and cleans up that one-off container upon completion; it does not match the exact lifecycle of **up**, and will not automatically start other services sharing only the `qa` profile, such as `inspector`, if they are not already running.

**Experiment note:** If `inspector` is still running from the immediately preceding `qa` step, **run --rm smoke** does not remove `inspector`. To prove that targeting `smoke` selects only `smoke` and its dependencies from a clean state, reset with **down** first before running the targeted command.

### 13. Experiment E: Enabling Multiple Profiles and OR Logic

After stopping/resetting test containers, run:

~~~bash
docker compose --profile tools --profile qa up -d --build
docker compose --profile tools --profile qa ps -a
~~~

Every service in the lab is selected: `api`, `cache`, `inspector`, `trace_helper`, and `smoke` (`smoke` may already have exited after running). **inspector is still a single service**—it does not create two duplicates just because both `tools` and `qa` are enabled.

| Active profiles | Inspector (tools, qa) | Trace helper (tools) | Smoke (qa) |
|---|---|---|---|
| None | No | No | No |
| **tools** | Yes | Yes | No |
| **qa** | Yes | No | Yes |
| **tools, qa** | Yes (one service) | Yes | Yes |

This model is equivalent to an **OR** operation across each service's `profiles` list. It is not an authorization system: selecting `qa` grants the API service no new permissions, and turning off `qa` does not bar anyone with Docker privileges from accessing images/secrets or running a service directly.

### 14. Profiles Are Not a Continuous Start/Stop Controller for Running Containers

An easily misunderstood situation:

1. You run **docker compose --profile tools up -d**, creating `inspector` and `trace_helper`.
2. Next you run **docker compose up -d** without a profile.
3. You expect `inspector` and `trace_helper` to be deleted or stopped automatically because `tools` is no longer enabled.

**Do not expect this.** Profiles mainly determine **the service set of the current Compose command**. They are not a continuous controller enforcing the state of every container created in earlier runs. To stop optional services, do so explicitly:

~~~bash
docker compose --profile tools stop inspector trace_helper
~~~

Depending on CLI context/version and active profile set, when acting on a profiled service by name, you may need to specify the profile or ensure the service is recognized as the target. To clean up the entire lab project, consistently use a command with the full set of profiles:

~~~bash
docker compose --profile tools --profile qa down
~~~

**Do not use `down -v` just to "turn off a profile."** That option can delete the Redis volume; it is not an on/off toggle for optional services.

Also distinguish **restart: unless-stopped** from **profiles**. Restart policies govern how Docker handles an already-created container when its main process exits; profiles govern whether a service is selected by a Compose command. Profiles do not guarantee an already-created container will stop on a continuous signal.

### 15. Interactions with Healthchecks, Networks, Volumes, and Secrets

Profiles change **service selection**, not these rules:

| Mechanism | Do profiles replace it? | Example |
|---|---|---|
| **depends_on** | No | Optional `inspector` still waits for `api` to be healthy when selected |
| **healthcheck** | No | API needs Redis `PING` to succeed before becoming healthy |
| **DNS/service name** | No | `inspector` calls **api:8000** over the internal network |
| **ports** | No | API publishes **127.0.0.1:8080** on the host independently of whether `tools` is enabled |
| **volumes** | No | Redis uses **redis_data**, with no automatic backup from profiles |
| **secrets/configs** | No | A service receives a secret only if granted the resource in Compose |
| **restart policy** | No | Profile options do not automatically restart an unhealthy container |
| **backup/restore** | No | Enabling no profile automatically creates a database backup |

**Profiles do not restrict who can run services.** Anyone with control over the Docker Engine for a project typically has very strong container privileges. When enabled, a debug service can reach resources on the same network as allowed by the runtime. Real systems must enforce authentication, least privilege, network segmentation, secrets, and separate Engine access controls.

For example, do not slap **profiles: [admin]** onto an unauthenticated dashboard and consider the dashboard protected. A profile merely keeps the service out of some `up` invocations; it creates no access control list, firewall, or authentication mechanism.

### 16. Designing Profiles for Local, Integration Testing, and Production

A realistic structure might look like:

~~~yaml
services:
  api:
    build: ./api

  db:
    image: postgres:16-alpine

  admin_ui:
    image: example/admin-ui:dev
    profiles: ["tools"]

  smoke:
    image: example/test-runner:dev
    profiles: ["qa"]

  loadgen:
    image: example/load-generator:dev
    profiles: ["performance"]
~~~

The **example/** images are structural illustrations, **not real images to pull and run**. Replace them with your project's artifacts before use.

Recommended operational rules:

- **Base services** should be components required for the core application to work: database, cache, backend, required reverse proxy. Do not assign a profile to a mandatory dependency and forget to enable it.
- **Local tools** should have their own profiles; limit publishing debug ports and never bake real credentials into images.
- **QA smoke/integration** should run via **--profile qa** or explicit job targeting in CI, then verify actual exit codes.
- **Load tests** need their own profile and resource limits; never enable them accidentally during deployment.
- **Production deployment** must explicitly specify commands, project name, file set, and active profiles; do not treat omitting `--profile` as a security policy.
- **Cleanup** must preserve named volumes and backups safely. Turning off a profile or deleting containers does not mean data may be deleted.

If you only want to change environment variables or ports between dev and prod without adding or removing services, **override files** or environment configs may fit better. Profiles are especially useful when **some services are workflow-optional**.

### 17. When Should You Use Profiles and When Should You Not?

| Need | Are profiles suitable? | Notes |
|---|---|---|
| Run diagnostic tools only on demand | **Yes** | Use **tools** |
| Run a smoke test job in CI | **Yes** | Use **qa** or target the service |
| Avoid starting a load generator by default | **Yes** | Use **performance**, limit access/resources |
| Disable API's required Redis in default mode | **No** if API still requires Redis | Easily creates an invalid dependency graph |
| Change configured hostnames/ports across environments | May not be needed | Use appropriate overrides/env |
| Restrict access permissions to an admin service | **Insufficient** | Needs auth, network/firewall, and Engine permissions |
| Ensure worker runs only when database is ready | Insufficient | Use **depends_on service_healthy** and retries |
| Auto-shut down a service when a profile is no longer enabled | **No** | Profiles are not a continuous controller |
| Maintain periodic backups | Insufficient | Requires backup/restore/retention mechanisms and proper automation |

### 18. Common Errors and Triage Procedure

| Symptom | Common cause | Investigation step |
|---|---|---|
| **docker compose up** does not create `inspector` | `inspector` has **profiles: [tools]**, profile not enabled | **docker compose --profile tools up -d** |
| Using **--profile tools** yet `smoke` does not run | `smoke` belongs only to **qa** | Enable `qa` or target `smoke` |
| Enabling **qa** makes `inspector` run | `inspector` has **profiles: [tools, qa]**; OR logic | Expected behavior |
| Targeting **inspector** yet **trace_helper** does not run | Targeting does not automatically run all peers in the same profile | Target `trace_helper` explicitly or enable `tools` |
| `smoke` job is **Exited (0)** | Job ran to completion successfully | Check logs/exit code; do not force it to run forever |
| **docker compose config --profiles** prints `tools`/`qa` yet no optional containers exist | Command lists profile names, not runtime status | Use **docker compose ps -a** |
| Omitting **--profile tools** yet `inspector` still exists | Container created in an earlier run | Stop/clean up deliberately; do not wait for profiles to auto-clean |
| Core API depends on a debug service filtered out by a profile | Flawed dependency design | Do not attach profiles to mandatory dependencies; reverse direction if sensible |
| Error caused by different dependency profile | Dependencies unavailable in the active model | Inspect profiles and **depends_on**; design valid groups |
| Profiles enabled yet API is unhealthy | Healthcheck/Redis runtime failure, not just service selection | **ps**, **logs**, **exec**, DNS, and readiness |
| CLI omits `--profile` yet `tools` still activates | **COMPOSE_PROFILES** present in shell or `.env` | Check CLI configuration sources |
| `compose.qa.yaml` exists yet `qa` does not activate | Override file differs from profile; neither implies the other | Pass **-f** for the right file and **--profile qa** when needed |
| **docker compose up inspector** fails with service not found | Wrong service name or Compose file is not the expected project | **config --services**, cwd, **-f**, **COMPOSE_FILE** |
| Using **docker compose down -v** to reset a profile | Deletes unrelated volume data | Never use `-v` unless intentionally wiping data |
| `inspector` works locally yet exposes sensitive service in prod | Profiles are not authorization; network too broad | Control networks, secrets, Engine permissions, and ops policies |

Recommended debug sequence:

1. Read **compose.yaml** and identify which services **have no profiles** and which do.
2. Check **COMPOSE_PROFILES** and **--profile** flags in the current command.
3. Determine whether the command **targets a service name**.
4. Run **docker compose config --quiet** and **docker compose config --profiles** to validate configuration and profile names.
5. Check **depends_on**: is any required dependency filtered out by a profile?
6. Run **docker compose ps -a** and **logs** to distinguish not created, running, unhealthy, or exited job.
7. When changing the container set, use **up/stop/down** with the matching profiles/project instead of deleting volumes speculatively.

### 19. Self-Check Exercises

**Exercise 1 — Default or optional?** A Compose model has unprofiled **api** and **cache**, **admin** tagged `tools`, and **smoke** tagged `qa`. Running **docker compose up -d** on a clean project with `COMPOSE_PROFILES` unset selects which services? Why do the other two services not start? **Answer:** `api` and `cache` (the two unprofiled services). `admin` and `smoke` have profiles that are not enabled and are not explicitly targeted.

**Exercise 2 — OR logic.** **inspector** has **profiles: [tools, qa]**. Enabling only **qa**—is `inspector` selected? **Answer:** Yes. Matching just one profile suffices.

**Exercise 3 — Targeting does not pull every peer.** Both `inspector` and `trace_helper` share `tools`. Running **docker compose up -d inspector** from a clean project without enabling `tools`—does `trace_helper` also run? **Answer:** No. `inspector` is explicitly targeted and only its required dependencies are evaluated.

**Exercise 4 — Distinguishing selection from dependency.** API has no `profiles`, yet sets **depends_on: debug_helper** while `debug_helper` has **profiles: [tools]**. Explain why the default model can be invalid; propose an alternative configuration with **debug_helper depends_on api**.

**Exercise 5 — Running all optional lab services.** Write the command enabling both **tools** and **qa** simultaneously. **Answer:** **docker compose --profile tools --profile qa up -d**. Explain why `inspector` still has only one container.

**Exercise 6 — Smoke test.** Why can `smoke` show **Exited (0)** in **ps -a** after enabling `qa` and still represent a successful test run? State the verification steps using **docker compose logs smoke** and exit status.

**Exercise 7 — COMPOSE_PROFILES.** A teammate did not type **--profile**, yet `inspector` was still created on `up`. Name at least two sources to check: shell variable **COMPOSE_PROFILES**, **.env** file, and existing containers from a prior run.

**Exercise 8 — Turning off `tools` after enabling it.** Run `tools` first, then run default `up`. Why must you not conclude `inspector` stopped merely because the second command lacked `--profile`? Write the deliberate stop/cleanup commands.

**Exercise 9 — Multi-environment configuration.** Design profiles **tools**, **qa**, and **performance** for an admin UI, smoke job, and load generator. State why required API/database services belong in default, and suggest ways to restrict ports and secrets of optional services.

**Exercise 10 — Do not confuse profiles with security.** An administrative dashboard has no authentication yet carries the **admin** profile. Why is this configuration insufficient to protect data? List the control layers needed beyond profiles.

### 20. Completion Checklist

- [ ] I can explain that services **without profiles** belong to the default model.
- [ ] I can explain that services **with profiles** do not normally run during default `up`.
- [ ] I know how to enable a profile via **--profile tools**.
- [ ] I know how to enable multiple profiles via multiple **--profile** flags or **COMPOSE_PROFILES**.
- [ ] I understand **profiles: [tools, qa]** is an **OR** condition, not **AND**.
- [ ] I understand **explicitly targeting a service** is an exception to profile activation.
- [ ] I know targeting `inspector` does not automatically start all other services in the same profile.
- [ ] I do not confuse **profiles** with **depends_on**, healthchecks, or networks.
- [ ] I know why a core service should not depend on an optional service being filtered out.
- [ ] I can inspect profiles using **docker compose config --profiles**.
- [ ] I use **ps -a/logs** to verify actual containers, not just the model.
- [ ] I can run the default API/Redis lab, plus optional `tools` and `qa`.
- [ ] I understand a one-shot smoke **Exited (0)** can be a successful outcome.
- [ ] I know profiles do not automatically delete previously created containers.
- [ ] I do not treat profiles as authentication, a firewall, or a secret manager.
- [ ] I do not use **down -v** just to turn off optional services or clean up an experiment.

Once all experiments are complete, clean up the lab project with the full profile set:

~~~bash
docker compose --profile tools --profile qa down
~~~

By default, **down** does not delete the named volume **redis_data**. If you want to preserve Redis data for further testing, omit **-v**; data can still be lost to other failures, because **volume persistence is not backup**. When returning, run **docker compose up -d --build** to start the two default services, or add the appropriate **--profile** flags for optional services.

**Expected outcome:** You accurately distinguish **services always enabled in the default model because they declare no `profiles`** from **optional services selected only when a matching profile is activated or when explicitly targeted**. You also know how to verify using Compose commands and container state, without confusing enabling a profile with dependency enforcement, automatic container shutdown, authorization, or recovery when a service fails.
