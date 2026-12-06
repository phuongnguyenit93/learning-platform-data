# CLI and Lifecycle

## Using `--build`, `--no-deps`, and `--force-recreate` Options in the Right Situations

A common command when developing multi-container applications is **docker compose up -d**. However, when editing source code, changing runtime configuration, or wanting to reinitialize a single container, the default **up** command does not always express the operator's exact intent. Docker Compose provides three important options:

- **--build:** proactively builds images for services that have a **build** configuration before starting them.
- **--no-deps:** does not start dependent services of the specified service in that command run.
- **--force-recreate:** recreates containers even when Compose detects no configuration or image changes.

This material belongs to the **CLI and Lifecycle** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The module focuses on declaring and operating multi-container stacks with services, networks, volumes, environment variables, and healthchecks; handling dependencies, secrets, persistent data, and issues in reproducible development or integration-testing environments.

This lesson focuses on **deciding which option to use based on the scenario**, how to combine them safely, and how to prove results via container state, logs, healthchecks, and HTTP requests.

### 1. Learning Outcomes

After completing this lesson, you will be able to:

1. Distinguish **building an image**, **creating/recreating a container**, **starting a container**, and **restarting a process/container**.
2. Choose **--build** when source code or a Dockerfile has changed and a new image is needed.
3. Use **--no-deps** when operating on a single service only and after confirming required dependencies are ready.
4. Use **--force-recreate** when a fresh container is needed even if configuration and image have not changed.
5. Combine **--build --no-deps --force-recreate** accurately for the intended goal without confusing them with data-deletion commands.
6. Diagnose errors caused by unready dependencies, unbuilt images, or unapplied container configuration.

### 2. Understanding the Three Lifecycle Layers

Docker Compose describes services in **compose.yaml**, yet the elements created from that configuration have different lifecycles.

| Object | Created by Which Operation? | Which Changes Require a New Action? |
|---|---|---|
| **Image** | Pulling an existing image or building from Dockerfile and source | Editing source, Dockerfile, or content copied into the image usually requires rebuilding |
| **Container** | Docker Engine creates from an image with the service's runtime config | Changing the image or container config requires recreation to apply |
| **Process inside container** | Runs CMD/ENTRYPOINT when the container starts | Can restart the same container without changing image/config |
| **Network/volume** | Compose creates or references declared resources | Usually exists independently of recreating a single container; lifecycle varies by type and cleanup command |

Example: a Dockerfile contains **COPY app.py .**. After editing **app.py** on the host, the running container still uses the code copied into the old image. **docker compose restart api** only stops and starts the existing container again; it **does not rebuild the image**. To get the new source into the container, you must **rebuild the image** and **recreate the container** from the new image.

Conversely, if you only change **environment** in Compose, **docker compose up -d api** can usually detect the configuration change and recreate the container; no image build is needed if source and Dockerfile did not change.

~~~mermaid
flowchart TD
    A["Are there changes to apply?"] --> B{"Changed source/Dockerfile packaged in the image?"}
    B -- "Yes" --> C["docker compose up -d --build api"]
    B -- "No" --> D{"Changed container configuration?"}
    D -- "Yes" --> E["docker compose up -d api"]
    D -- "No" --> F{"Want to replace container despite no changes?"}
    F -- "Yes" --> G["docker compose up -d --force-recreate api"]
    F -- "No" --> H["Keep existing container"]
    C --> I{"Handle only api and dependencies already ready?"}
    E --> I
    G --> I
    I -- "Yes" --> J["Add --no-deps"]
    I -- "No" --> K["Let Compose handle dependencies per declaration"]
~~~

Note: the diagram only guides operational choices. Building, recreating, and starting can all fail due to registries, filesystem permissions, host ports, dependencies, or application errors.

### 3. What Exactly Do the Three Options Do?

#### 3.1. **--build**: Build Images Before Running Services

Example:

~~~bash
docker compose up -d --build api
~~~

This command tells Compose to **build the image** for the relevant service with a **build** declaration, then start or update the necessary containers. If the build produces a new image, Compose can recreate the container to use that image.

**--build does not mean bypassing the build cache.** The builder can still reuse cached layers if corresponding inputs have not changed. When you truly need to investigate cache issues, you can run:

~~~bash
docker compose build --no-cache api
docker compose up -d api
~~~

For a service declaring only **image** without **build**, **--build** does not invent a Dockerfile or rebuild a registry-pulled image. Pulling an image tag from a registry is a separate concern, handled with **docker compose pull** or an appropriate pull policy.

When editing **app.py** and the Dockerfile uses **COPY app.py .**, a concise way to both build and run is **docker compose up -d --build api**. If you did not modify the image and only changed environment variables, adding **--build** is usually unnecessary.

#### 3.2. **--no-deps**: Skip Starting Dependencies

Example:

~~~bash
docker compose up -d --no-deps api
~~~

Compose processes the **api** service without starting services declared as its dependencies in that command, such as **redis** or **db** in **depends_on**. This is useful if the database/cache is **already running and healthy**, and you only need to update the API.

**--no-deps does not delete, stop, or isolate running dependencies.** Nor does it remove the application's need to connect to the database/cache. If a dependency does not exist yet or is stopped, the API can still start but return connection errors or become **unhealthy**.

Having **depends_on: condition: service_healthy** in YAML does not mean **--no-deps** will automatically start and wait for dependent services; this option explicitly skips starting dependencies. Therefore, you must verify dependencies are ready before using it.

#### 3.3. **--force-recreate**: Force Container Recreation

Example:

~~~bash
docker compose up -d --force-recreate api
~~~

Normally, **up** compares the desired config/image against existing containers and recreates only when needed. **--force-recreate** requires recreating the container even if no differences are detected.

Distinction:

- **Restart:** starts **the same container** again without automatically updating configuration or image.
- **Recreate:** removes the old container and creates a **new container** from the image/configuration Compose uses.
- **Rebuild:** creates or updates an **image** from Dockerfile/source.

**--force-recreate by itself does not rebuild images.** If new code has not been built into the image, the recreated container still runs the old code.

Do not confuse **--force-recreate** with **docker compose down -v**. Recreating a container does not mean deleting named volumes. However, data residing solely in the old container's writable filesystem layer is lost when the container is replaced; data in anonymous volumes follows separate reuse rules, so check mount configurations. Do not add **--renew-anon-volumes** or **down -v** unless you intend to handle the corresponding data.

### 4. Placing Commands Side by Side

| Command | Rebuild Image? | Skip Dependency Handling? | Force New Container Even Without Changes? | Situation |
|---|---|---|---|---|
| **docker compose up -d api** | Does not proactively rebuild | No | No | Applying changed config or running the service |
| **docker compose up -d --build api** | Yes, if service has **build** | No | No; recreates when needed | Source/Dockerfile changed |
| **docker compose up -d --no-deps api** | Does not proactively rebuild | Yes | No | Updating only the service when dependencies are ready |
| **docker compose up -d --force-recreate api** | Does not proactively rebuild | No | Yes | Wanting to replace container with current config/image |
| **docker compose up -d --build --no-deps api** | Yes, if it has **build** | Yes | No; recreates when needed | Developing API without affecting dependency startup |
| **docker compose up -d --no-deps --force-recreate api** | Does not proactively rebuild | Yes | Yes | Replacing only API to reset container/runtime state |
| **docker compose up -d --build --no-deps --force-recreate api** | Yes, if it has **build** | Yes | Yes | Need a fresh build and guaranteed replacement of API alone |
| **docker compose restart api** | No | Does not run **up** workflow | No | Only need to restart the current container |

**Scope note:** In commands with **--no-deps**, Compose does not start dependencies per **depends_on**. In the other commands, Compose can evaluate and handle dependent services per configuration. When updating **a single service**, put the service name at the end of the command and consider **--no-deps** after confirming dependencies are already running.

**Do not blindly use all three options by default for every deploy.** Rebuilding wastes resources when source has not changed; force recreating causes unnecessary container disruption; no-deps can skip broken or unstarted dependencies.

### 5. Hands-On Lab: Python API and Redis

We build a two-service stack:

- **api**: a Python HTTP API built from source; **/** increments a counter in Redis, **/health** checks the Redis connection.
- **redis**: uses the **redis:7-alpine** image with a healthcheck, a named volume, and AOF persistence to easily observe data across container recreations.

The lab's goal is to intentionally replace the API image and recreate the API container while Redis continues serving requests.

#### 5.1. Prerequisites and Directory Structure

Requires working Docker Engine and Compose v2, internet access to pull images/build dependencies on first run, host port **8000** free, an editor, and a terminal. Use a dedicated directory:

~~~text
compose-flags-lab/
├── compose.yaml
└── api/
    ├── Dockerfile
    ├── requirements.txt
    └── app.py
~~~

Run all subsequent Compose commands **from the compose-flags-lab directory**.

#### 5.2. Create the `api` Service Source

Create **api/requirements.txt**:

~~~text
redis==6.2.0
~~~

Create **api/app.py**:

~~~python
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from redis import Redis
from redis.exceptions import RedisError


client = Redis(
    host=os.getenv("REDIS_HOST", "redis"),
    port=int(os.getenv("REDIS_PORT", "6379")),
    decode_responses=True,
    socket_connect_timeout=2,
    socket_timeout=2,
)


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, payload):
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path not in ("/", "/health"):
            return self.respond(404, {"error": "not found"})

        try:
            if self.path == "/health":
                client.ping()
                return self.respond(200, {"status": "ok"})

            count = client.incr("visit_count")
            return self.respond(200, {
                "source": "v1",
                "message": os.getenv("APP_MESSAGE", "Hello Compose"),
                "visits": count,
            })
        except RedisError as exc:
            self.log_error("Redis unavailable: %s", exc)
            return self.respond(503, {"status": "unhealthy"})


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

Create **api/Dockerfile**:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .
EXPOSE 8000

CMD ["python", "-u", "app.py"]
~~~

The line **COPY app.py .** is the key point: the code is packaged into the image during build. Editing **app.py** on the host does not automatically update the code version inside the container.

#### 5.3. Compose Declaration

Create **compose.yaml**:

~~~yaml
name: compose-flags-lab

services:
  redis:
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
      REDIS_HOST: redis
      REDIS_PORT: "6379"
      APP_MESSAGE: "Hello Compose"
    depends_on:
      redis:
        condition: service_healthy
    ports:
      - "127.0.0.1:8000:8000"
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s

volumes:
  redis_data:
~~~

No custom network is declared because Compose creates a **default network** for the project; both services communicate via internal DNS, where the API calls **redis:6379**. Redis publishes no ports to the host. Service **api** publishes port 8000 only on host loopback for this lab.

Redis's **healthcheck** runs **redis-cli ping**; the API's healthcheck calls **/health**, which tests Redis via the Python client. **depends_on** with **service_healthy** makes Compose wait for Redis to be healthy when starting the API in operations that do not skip dependencies. It **does not replace fault-tolerance mechanisms if Redis loses connection later**.

Redis in this lab has no authentication enabled and is strictly for a local development project. Do not expose Redis externally or use this exact setup with real data. Real stacks require secrets, authentication, access controls, backups, and resource limits.

#### 5.4. Initial Startup

~~~bash
docker compose version
docker compose config --quiet
docker compose up -d --build
docker compose ps
docker compose logs --tail=50 api redis
~~~

The **up -d --build** command builds the API and starts the services. Wait for healthchecks to complete, then call from the host:

~~~bash
curl http://127.0.0.1:8000/
curl http://127.0.0.1:8000/health
~~~

If using PowerShell where **curl** is an alias, invoke **curl.exe**. The **/** response looks like:

~~~json
{"source": "v1", "message": "Hello Compose", "visits": 1}
~~~

The **visits** count increases on each successful request. The **/health** endpoint returns **{"status":"ok"}** when Redis is ready. The counter does not necessarily start at 1 if you ran the lab previously and kept the named volume.

### 6. Scenario A: Source Code Changed, Need **--build**

Open **api/app.py** and replace:

~~~python
"source": "v1",
~~~

with:

~~~python
"source": "v2",
~~~

Run:

~~~bash
docker compose up -d --build api
docker compose ps
curl http://127.0.0.1:8000/
~~~

**Expected:** the **source** field changes to **v2**. Compose rebuilds the image for the API; if the image changed, **up** creates a container using the new image. **--force-recreate** is usually **unnecessary** in this step because Compose recognizes the updated image.

For comparison, if you only ran:

~~~bash
docker compose restart api
~~~

Docker would only restart the existing container. If the new source version **was never built and applied**, the API still returns content from the old image. Do not test this difference after already building successfully, because by then the new image is already applied; to test it yourself, change **v2** to **v3** and run **restart** before **up --build**.

You can split the operation into two commands equivalent in intent:

~~~bash
docker compose build api
docker compose up -d api
~~~

**--build** on **up** simply requests building before running; it does not mean skipping cache. If a build still shows old source, check **build.context** paths, **COPY** statements, **.dockerignore**, build output, and which image the container is using.

### 7. Scenario B: Update Only the API, Using **--no-deps**

Suppose Redis is running stably; you do not want Compose to start or reprocess dependencies when editing the API.

First verify Redis is actually running and ready:

~~~bash
docker compose ps
docker compose exec redis redis-cli ping
~~~

Expect **PONG** from Redis and **healthy** in **docker compose ps** once state stabilizes.

Next edit **api/app.py** from **"source": "v2"** to **"source": "v3"**, then run:

~~~bash
docker compose ps -q redis
docker compose up -d --build --no-deps api
docker compose ps -q redis
docker compose ps
curl http://127.0.0.1:8000/
~~~

The two **ps -q redis** commands before and after allow comparing the **container ID**: as long as no other command touched Redis, Redis's ID stays unchanged. The API built the new code, and **source** becomes **v3**. The **--no-deps** option ensures this **up** operation does not automatically start the API's Redis dependency.

**When to use:** fixing an API bug, redeploying a worker, or running a target service in an integration-test stack when databases and dependencies are serving stably.

**When not to use:** starting a stack on a clean machine when Redis does not exist yet, or when dependencies are failing. If you run **docker compose up -d --build --no-deps api** while Redis is not running, the API may start, yet endpoints requiring Redis return HTTP 503 and the healthcheck fails. When Compose needs to evaluate dependencies automatically, omit **--no-deps** and run **docker compose up -d --build api** or bring up the whole stack.

### 8. Scenario C: Unchanged Image, Yet **--force-recreate** Is Needed

In some tests, you want to guarantee the API container is a brand-new instance even though Compose thinks the image and configuration are unchanged. For example: checking whether the application starts cleanly from a fresh container state, replacing a container after manual intervention inside it, or verifying a new container reattaches networks and volumes as declared.

Record the IDs of API and Redis:

~~~bash
docker compose ps -q api
docker compose ps -q redis
~~~

Then run:

~~~bash
docker compose up -d --no-deps --force-recreate api
docker compose ps -q api
docker compose ps -q redis
curl http://127.0.0.1:8000/
~~~

**Expected:** **api**'s container ID changes; **redis**'s container ID does not change; the API still runs **v3** code because no new source build occurred. The **visits** counter continues incrementing since Redis data in the separate service persists.

Why combine with **--no-deps**? Because you want to scope the operation to **api**. Without specifying it, **up** may evaluate dependencies too; in this lab there is no need to touch Redis.

**Data warning:** recreating a container replaces the old container's writable layer. Any data residing only in that writable layer, not saved to a volume or external system, is lost. Named volumes persist through normal recreation. For **anonymous volumes**, Compose can retain previously attached volumes during recreation; **-V / --renew-anon-volumes** is a separate mechanism used to create new anonymous volumes. Do not confuse this behavior with **down -v**, which can delete project volume data.

### 9. Scenario D: When to Combine All Three Options?

A command containing all three options is:

~~~bash
docker compose up -d --build --no-deps --force-recreate api
~~~

The command expresses three independent requirements:

1. **--build:** rebuild the API image from source.
2. **--no-deps:** do not start Redis just because the API declares a dependency.
3. **--force-recreate:** create a new API container regardless of whether Compose detects differences.

**Use when:** you have verified Redis is ready, source/Dockerfile may have changed, and the task requires **guaranteeing a fresh recreation of only the API** (for instance, testing fresh startup of a container from the just-built image). This combination clearly conveys intent in pipelines/test scripts.

**Do not use mechanically when:** merely starting the stack for the first time, dependencies are not running yet, temporary data inside the container's writable layer must be preserved, or only environment variables changed without needing an image rebuild. This combination can interrupt requests while replacing the container; user-facing systems require appropriate deployment and testing strategies.

### 10. Additional Scenario: Changing Config Without Changing Source

Edit **compose.yaml**:

~~~yaml
environment:
  REDIS_HOST: redis
  REDIS_PORT: "6379"
  APP_MESSAGE: "Config updated"
~~~

This is a **runtime configuration** change, without editing code **COPY**'d into the image. After ensuring Redis is healthy:

~~~bash
docker compose up -d --no-deps api
curl http://127.0.0.1:8000/
~~~

**Expected:** the **message** field changes to **Config updated** because Compose detects the configuration difference and recreates the container to pass the new environment. **--build** is not needed. **--force-recreate** is also usually unnecessary because Compose already has a reason to recreate.

Likewise, using **docker compose restart api** is not a reliable way to apply **environment** changes in Compose because it only restarts the current container, keeping its creation-time configuration.

### 11. Systematic Verification via CLI

| Check | Command | What It Verifies |
|---|---|---|
| Is YAML valid? | **docker compose config --quiet** | Compose parses and validates the effective configuration |
| Which services are in the project? | **docker compose config --services** | Service names to specify at the end of commands |
| Which containers are running? | **docker compose ps** | State, health, published ports |
| Was the API recreated? | **docker compose ps -q api** before/after | Whether the container ID changed |
| Was Redis replaced? | **docker compose ps -q redis** before/after | Whether the dependency kept the same container ID |
| Is Redis ready? | **docker compose exec redis redis-cli ping** | Whether Redis responds to commands |
| Build or runtime errors? | **docker compose logs --tail=80 api redis** | Errors from the app/dependencies while containers run |
| Which images do containers use? | **docker compose images** | Images currently attached to project containers |
| Does API return the right version? | **curl http://127.0.0.1:8000/** | Actual **source**, **message**, and counter fields |
| Is API dependency healthy? | **curl -i http://127.0.0.1:8000/health** | HTTP 200 when Redis connects; 503 when not |

If **docker compose up** fails before containers run, inspect build/pull logs and the build context path. If containers run yet the API returns 503, inspect Redis's healthcheck, the **redis** network service name, API logs, and environment settings; **--force-recreate** will not magically fix a broken Redis instance.

### 12. Controlled Experiment: Risks of Using **--no-deps**

To observe its limits, intentionally stop Redis **in the lab**:

~~~bash
docker compose stop redis
docker compose up -d --no-deps --force-recreate api
docker compose ps
curl -i http://127.0.0.1:8000/health
~~~

Compose can recreate the API even while Redis is stopped, yet because of **--no-deps** it does not automatically start Redis. The API's **/health** endpoint returns **503** when it cannot connect; after repeated probes, its status may become **unhealthy**. This confirms **--no-deps does not eliminate the API's need for Redis**.

Recover:

~~~bash
docker compose start redis
docker compose exec redis redis-cli ping
curl -i http://127.0.0.1:8000/health
docker compose ps
~~~

Once Redis is truly ready, the lab API can reconnect on new requests. In a real application, you must manage timeouts, backoff, retries, and behavior when dependencies temporarily disconnect. **depends_on** with a healthy condition assists **startup** ordering, not automatic recovery for all runtime scenarios.

### 13. Common Errors and How to Handle Them

| Symptom | Common Cause | Resolution |
|---|---|---|
| Edited **app.py** yet API returns old **source** | New image not built or still using old image/container | Check **build.context**, **COPY**, run **up -d --build api** |
| **--build** ran yet code is still old | Edited wrong file, different build context location, **.dockerignore** excluded file, unexpected cache/inputs | Check context path, build output, contents inside image/container; if needed run **docker compose build --no-cache api** |
| **--force-recreate** used yet API still runs old code | Option creates a new container from the existing image without rebuilding | Add **--build** or build manually first |
| **--no-deps** and API is **unhealthy** | Redis/database not running or lost connection | Check **docker compose ps**, **logs**, start/up dependency; verify network and hostname |
| Used **restart** yet environment stays old | Old container retains creation-time environment | Use **docker compose up -d api** to apply config changes |
| New code/config present yet requests still fail | App or healthcheck bug, no longer a CLI issue | View **logs**, test endpoints and Redis connectivity |
| Port 8000 reports **already allocated** | Another process bound the host port | Change host port or free the port then **up** again |
| Redis lost data after cleaning up project | Volume deleted or persistence misconfigured | Check volume/AOF/backups; avoid **down -v** when data must be kept |
| Container ID unchanged after **up -d api** | Compose saw no image or config change | This may be correct behavior; only add **--force-recreate** if a fresh container is required |
| Wanted to replace all containers but only API changed | Specified **api** and/or **--no-deps** | Clarify intended update scope; operate on the full stack if actually needed |

**Common diagnostic mistake:** seeing an unresponsive app and repeatedly running **--build --force-recreate**. That will not fix an occupied host port, wrong DNS name, unhealthy database, or incorrect secret. First determine whether the fault lies in the image, the container, or a dependency.

### 14. Data Management and Impact Scope

Several similar-looking commands have distinctly different consequences:

| Command | Container | Image | Compose-Declared Named Volume |
|---|---|---|---|
| **docker compose stop** | Stopped but still exists | Kept | Kept |
| **docker compose restart api** | Restarts current API container | Kept | Kept |
| **docker compose up -d --force-recreate api** | Replaces container when applied | Uses existing image | Kept per declared mount |
| **docker compose down** | Removes project containers/networks | Normally kept | Keeps named volumes by default |
| **docker compose down -v** | Removes containers/networks and related volumes | Normally kept | Removes declared volumes/container-attached anonymous volumes, risking data loss |

**Pay special attention:** critical data must reside in named volumes/bind mounts or external storage services with proper backup/restore. Recreating a container is not a backup operation. In multi-replica environments, systems serving live traffic may need rolling updates or dedicated orchestration; a single Compose **up --force-recreate** command does not automatically guarantee zero downtime.

### 15. Self-Practice Exercises

**Exercise 1 – Choose the right command.** Match each scenario to the appropriate command:

| Scenario | Suggested Command |
|---|---|
| Changed **api/app.py** source; Compose should start Redis if not running | **docker compose up -d --build api** |
| Changed API source and Redis is healthy; want to skip dependency handling | **docker compose up -d --build --no-deps api** |
| No source/config change, yet a fresh API container is mandatory; Redis is healthy | **docker compose up -d --no-deps --force-recreate api** |
| Want to rebuild API and force a fresh API container without touching healthy Redis startup | **docker compose up -d --build --no-deps --force-recreate api** |
| Only changed **APP_MESSAGE** in Compose and Redis is healthy | **docker compose up -d --no-deps api** |
| Only need to restart API with existing image and environment | **docker compose restart api** |

**Exercise 2 – Prove recreation.** Record container IDs of API and Redis, run **docker compose up -d --no-deps --force-recreate api**, record both IDs again. Explain why only the API ID changed; use **curl** to prove the visit counter remains in Redis.

**Exercise 3 – Identify operational mistake.** A teammate edited API code and ran **docker compose restart api**, yet responses still show old content. State the cause, the proper command, and a verification command. Hint: contrast code **COPY**'d into the image with **up -d --build api**, then verify HTTP output.

**Exercise 4 – Stopped dependency.** Try stopping Redis, running **--no-deps --force-recreate** on the API, and observing HTTP 503. Explain why **depends_on** does not auto-fix this situation, then restore Redis.

**Exercise 5 – Avoid losing data.** Explain why **docker compose down -v** should not be used merely to deploy new API code. Point out how data in **redis_data** differs from data in the API container's writable layer.

### 16. Pre-Run Decision Checklist

- [ ] I know what the **target service** is and whether to act on the whole stack or one service.
- [ ] If source/Dockerfile changed, I decided **whether --build is needed**.
- [ ] If choosing **--no-deps**, I verified dependencies are running and ready.
- [ ] If choosing **--force-recreate**, I know why a fresh container is mandatory and what temporary data may be lost.
- [ ] I know **--build** does not mean **--no-cache**, and **--force-recreate** does not mean rebuild.
- [ ] I verified **docker compose config --quiet**, image access permissions, and host ports.
- [ ] I know how to verify results via **ps**, container IDs, logs, healthchecks, and endpoints.
- [ ] I do not run **down -v** on volumes holding data that needs to be kept.

**Expected outcome:** You can choose and combine **--build**, **--no-deps**, and **--force-recreate** according to the real requirements of a multi-container Compose stack. Decisions are based on what actually changed—image, container config, or dependency state—and verified via CLI output rather than running commands repeatedly.
