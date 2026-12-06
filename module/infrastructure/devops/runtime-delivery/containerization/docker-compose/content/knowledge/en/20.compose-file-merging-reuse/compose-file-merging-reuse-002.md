# Configuration Merging and Reuse

## Understanding Default Files and Override Files Loaded When `-f` Is Not Specified

When starting with Docker Compose, we typically place a **compose.yaml** file in the project directory and run **docker compose up -d**. Later, the team creates **compose.override.yaml** to add local access ports, bind mounts, or debug variables. Key point: **Docker Compose can automatically load and merge both files when you do not specify a Compose file list**. Therefore, the exact same **docker compose up -d** command can produce an effective configuration quite different from what you see inside **compose.yaml** alone.

Conversely, when you run:

~~~bash
docker compose -f compose.yaml up -d
~~~

you have **explicitly specified the Compose file**. The **compose.override.yaml** file will **no longer be merged automatically simply because it exists**. To include both, list both in order:

~~~bash
docker compose -f compose.yaml -f compose.override.yaml up -d
~~~

This is a very practical difference between **automatic default file discovery** and **specifying a file list with `-f`**. It explains common issues such as: "My machine opens port 8088 automatically, but CI does not have that port," "Why is the API running in debug mode even though compose.yaml says production?" or "Why did I add a compose.dev.yaml file and Compose didn't read it automatically?"

This lesson belongs to the **Configuration Merging and Reuse** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The overall module focuses on declaring and operating multi-container stacks with services, networks, volumes, environment variables, healthchecks, dependencies, secrets, and persistent data for reproducible development/integration testing environments. This lesson focuses on **which files Compose selects**, **which override file is auto-loaded**, **basic merge rules**, and **how to verify the effective configuration before creating containers**.

### 1. Learning Objectives

After this lesson, you will be able to:

1. Explain which configuration files Compose automatically looks for when a command **omits `-f`**.
2. Recognize the preferred name **compose.yaml**, the variant **compose.yml**, and legacy names **docker-compose.yaml/docker-compose.yml**.
3. Understand the role of **compose.override.yaml** or supported variants as a **default merge file** for a project.
4. Distinguish **auto-loaded** files from custom-named files like **compose.dev.yaml**, **compose.ci.yaml**, and **compose.prod.yaml** that must be explicitly specified.
5. Explain why **`-f`** and the **`COMPOSE_FILE`** environment variable change the input file set.
6. Observe the merging of **services**, **environment**, and **ports** mappings, and understand several list exceptions.
7. Use **docker compose config**, **config --services**, and file/environment checks to prove the effective configuration.
8. Run a two-file lab with **API + Redis**, observing the override file add **APP_MODE=local** and publish port 8088.
9. Design local, CI, and production workflows without inadvertently loading developer-only override configurations.
10. Troubleshoot common errors when the working directory, filename, **`-f`** order, relative paths, and variable interpolation do not behave as expected.

### 2. What Is a Default Compose File?

Under modern conventions, the recommended Compose filename is **compose.yaml**. Compose also supports **compose.yml**; **docker-compose.yaml** and **docker-compose.yml** are kept for backward compatibility with older projects.

| Filename | Common Role | Part of Default Compose Filenames? |
|---|---|---|
| **compose.yaml** | Main configuration file, recommended | **Yes**, preferred name |
| **compose.yml** | YAML extension variant | **Yes** |
| **docker-compose.yaml** | Legacy name for compatibility | **Yes** |
| **docker-compose.yml** | Common legacy name | **Yes** |
| **compose.override.yaml** | Default override file alongside main config | **Can be auto-merged** when using default discovery |
| **compose.override.yml** | Override extension variant | **Supported under override convention** |
| **docker-compose.override.yml** | Legacy override naming | Usable with corresponding legacy convention; verify in CLI |
| **compose.dev.yaml** | Team-chosen file for development | **Not auto-discovered just for having "dev" in the name** |
| **compose.ci.yaml** | Team-chosen file for CI testing | **Not auto-discovered** |
| **compose.prod.yaml** | File for operational environments | **Not auto-discovered** |

When **compose.yaml** and legacy filenames coexist in the same location, Compose prefers the canonical name **compose.yaml**. Avoid placing multiple default-named base files side by side and guessing which one gets picked; standardize on one base filename across the repository.

In typical usage without **`-f`**, the CLI looks for Compose files starting from the **current working directory** and may traverse up **parent directories** to identify the project. Consequently, running a command inside a repository subdirectory can still pick up **compose.yaml** in a parent directory. That is convenient, but it can also cause confusion if you are in another branch directory or have nested projects.

**Not every `.yaml` file is read automatically.** Compose searches according to defined default filenames and rules; **compose.ci.yaml** is only merged when explicitly referenced via **`-f`**, **`COMPOSE_FILE`**, or another explicit configuration mechanism.

### 3. Role of `compose.override.yaml`

When using **compose.yaml** as the main file under default discovery and **compose.override.yaml** is present in the same project, Compose **merges the override** whenever you invoke a command **without supplying an `-f` list**.

Example directory:

~~~text
shop-stack/
├── compose.yaml
├── compose.override.yaml
└── api/
    ├── Dockerfile
    └── app.py
~~~

The command:

~~~bash
docker compose config
~~~

shows you the **merged configuration**, not just the contents of **compose.yaml**. The override file usually only needs to define the sections you want to add or change, for instance:

~~~yaml
# compose.override.yaml
services:
  api:
    environment:
      APP_MODE: "development"
    ports:
      - "127.0.0.1:8088:8000"
~~~

If the main file also defines the **api** service, Compose **merges the configuration of that same service** rather than creating a differently named service. The override file **does not have to repeat the entire image/build/network/volumes** configuration of the base service.

**Typical purposes of an override:** local machine development, publishing a local port, increasing log levels, enabling a debug service, or attaching bind mounts for rapid code changes. However, that is merely a **usage convention**, not an environment-protection boundary: if the default override file exists in a CI checkout and the CLI runs without **`-f`**, CI will also automatically load those changes.

### 4. File Selection Rules: Without `-f`, With `-f`, and `COMPOSE_FILE`

Simple decision diagram:

~~~mermaid
flowchart TD
    Start["docker compose ..."] --> Explicit{"Has -f / --file?"}
    Explicit -->|"Yes"| F["Use listed files in order"]
    Explicit -->|"No"| CF{"Is COMPOSE_FILE set?"}
    CF -->|"Yes"| Env["Use file list specified by COMPOSE_FILE"]
    CF -->|"No"| Auto["Find base file by default convention"]
    Auto --> Override["Merge default override if present"]
    F --> Effective["Effective Compose config"]
    Env --> Effective
    Override --> Effective
    Effective --> Apply["config / up / ps / down for project"]
~~~

Cases to remember:

| Invocation | Files Used for That Invocation | Is Default Override Auto-Added? |
|---|---|---|
| **docker compose config** | Valid default base and default override if present | **Yes**, in auto-discovery context |
| **docker compose up -d** | Same auto-discovered file set | **Yes** |
| **docker compose -f compose.yaml config** | Only **compose.yaml** (excluding explicit internal `include`/`extends`) | **No** |
| **docker compose -f compose.yaml -f compose.override.yaml config** | Both files in exact order | Merged because **explicitly listed** |
| **docker compose -f compose.yaml -f compose.ci.yaml config** | Base + CI, in order | **Does not auto-add** `compose.override.yaml` |
| **COMPOSE_FILE=compose.yaml:compose.ci.yaml** on systems supporting that separator | File set from `COMPOSE_FILE` value | **Does not auto-add** remaining override file |
| **docker compose --env-file ./stage.env config** | Changes interpolation variable source; Compose file list still follows file selection rules unless that source defines **COMPOSE_FILE** | Do not equate **`--env-file`** with **`-f`** |

**Precedence:** explicit CLI **`-f`** flags select Compose files instead of automatic discovery. The **`COMPOSE_FILE`** environment variable (from the shell or an env source read by Compose) also selects files when **`-f`** is omitted. Therefore, **omitting `-f` does not guarantee Compose is using default discovery** if **`COMPOSE_FILE`** is set.

**`COMPOSE_FILE` path separator:** how path lists are delimited in this variable depends on the operating system and can be customized with **`COMPOSE_PATH_SEPARATOR`**. On Unix-like environments, a colon is typical; on Windows, a semicolon is typical. For cross-platform documentation and CI verification, prefer **`-f file1 -f file2`** when selecting multiple files.

**`-f` and `--env-file` do different things:**

- **`-f`/`--file`** selects **Compose YAML files to merge**.
- **`--env-file`** specifies the environment variable source for **Compose configuration interpolation**.
- **`services.api.env_file`** supplies **runtime environment variables to the API container**.
- A **`.env`** file containing **`COMPOSE_FILE=...`** can affect file selection; that happens because of the **`COMPOSE_FILE` value**, not because `.env` files are Compose YAML files.

### 5. Filenames May Be Right While You Are in the Wrong Directory

Suppose the repository looks like:

~~~text
projects/
├── platform/
│   ├── compose.yaml
│   ├── compose.override.yaml
│   └── api/
└── other-app/
    └── compose.yaml
~~~

When inside **projects/platform**, **docker compose config** detects the `platform` project. When inside **projects/other-app**, it detects a different stack. When inside **projects/platform/api** with no Compose file directly there, Compose can search parent directories and pick `platform`.

Running from the wrong working directory (`cwd`) can cause you to:

- See unrelated services in **config --services**.
- Accidentally apply an override from another project.
- Write to another project's volume if project names and config paths shift.
- Think your new file edits have no effect while the CLI is actually reading a different file.

**How to avoid this:** document the execution directory clearly in README/CI, use **`-f`** with explicit paths when needed, and verify **docker compose config** output before running **up/down** on systems holding data.

### 6. Merging Combines Configurations, Not Simply Replacing Whole Files

Suppose base is:

~~~yaml
services:
  api:
    image: example/api:1.0
    environment:
      APP_MODE: "base"
      CACHE_HOST: "cache"
    depends_on:
      - cache
~~~

Override:

~~~yaml
services:
  api:
    environment:
      APP_MODE: "local"
      FEATURE_PREVIEW: "true"
~~~

Semantically, the effective configuration is:

~~~yaml
services:
  api:
    image: example/api:1.0
    environment:
      APP_MODE: "local"
      CACHE_HOST: "cache"
      FEATURE_PREVIEW: "true"
    depends_on:
      - cache
~~~

Values in the **`environment`** mapping are merged by **variable name**: **`APP_MODE`** in the later file overrides the earlier one; **`CACHE_HOST`** from base remains; **`FEATURE_PREVIEW`** is added.

However, **not all lists and fields in Compose are handled the same way**:

| Configuration Type | Practical Rule to Remember | Risk If Misguessed |
|---|---|---|
| **services** mapping | Same service name is merged | Thinking the later file defines an independent service |
| **environment** mapping | Matching keys are overridden by later file; other keys are kept | Assuming the entire previous environment is wiped |
| **labels** mapping | Merged by label name | Old labels may remain |
| **command**, **entrypoint** | New values usually **replace** previous ones rather than concatenating | Thinking commands get joined together |
| **healthcheck.test** | New test replaces under a special rule rather than joining command parts | Healthcheck becomes invalid if mis-merged |
| **ports** | List has its own merge/identity rules; different mappings can coexist | Changing host port in override may add a port instead of removing the old one |
| **volumes** under service | Merged based on mount **target** in corresponding cases | Two mounts on the same target can conflict or the later replaces the earlier |
| **networks**, **secrets**, **configs** | Have specific set and identity rules | Guessing "override replaces the whole list" can be wrong |

Never say "the later file always replaces everything." Compose merge rules distinguish mappings, scalars, different kinds of sequences, and specially handled fields. On supported versions, **`!reset`** or **`!override`** tags allow intentional replacement or removal; they have specific version support requirements, so verify your plugin version and **docker compose config** if you use them. The main lab deliberately uses fields with predictable results and requires no extension tags.

### 7. Why Are `ports` Especially Easy to Misunderstand?

Suppose base already publishes:

~~~yaml
services:
  api:
    image: example/api:dev
    ports:
      - "127.0.0.1:8080:8000"
~~~

You add an override intending to change 8080 to 8088:

~~~yaml
services:
  api:
    ports:
      - "127.0.0.1:8088:8000"
~~~

**Do not assume** only port 8088 will remain. Under Compose's merge mechanism, two port entries with different identities (by publish/target/protocol/IP tuple) can **both be present** in the final configuration. That can cause host port conflicts as well as unintentionally expose an extra access surface.

Safer design approaches:

1. **Do not publish the API port in base** when base is meant for internal communication; let the local override file add the needed port mapping.
2. If you truly must replace the entire **ports** list, use the override/reset syntax supported by your Compose version and inspect **docker compose config**.
3. Separate files per environment so each only has intentional port lists; prevent overrides from auto-loading unexpectedly in production.
4. Check host bindings: **127.0.0.1:8088:8000** restricts publishing to the host loopback for labs, unlike **0.0.0.0:8088:8000** which exposes across host interfaces.

**Ports are not needed for the API to call Redis on a Compose network.** If services share a network, the API can connect to **cache:6379** without Redis publishing a port on the host. This reduces risk when merging multi-environment configurations.

### 8. Lab: Base Configuration + Auto-Loaded Override

We will build a two-service stack:

- **cache:** Redis with a `redis-cli ping` healthcheck, named volume **redis_data**, and no port published to the host.
- **api:** A custom-built Python HTTP API; calls Redis via service name **cache** and returns JSON describing **APP_MODE**, **GREETING**, and **OVERRIDE_MARKER**.
- **compose.yaml:** base definition sufficient to run internally, **without publishing the API port**.
- **compose.override.yaml:** overrides **APP_MODE**, adds **OVERRIDE_MARKER**, and publishes the API at **127.0.0.1:8088**.
- **.env:** optional file demonstrating interpolation of **HOST_PORT**; it does not automatically become a runtime variable in the API.

When running **docker compose up -d --build** without **`-f`**, the API receives both the new variables and the published host port. When running **docker compose -f compose.yaml config**, we will see **no 8088 mapping and no OVERRIDE_MARKER**.

#### 8.1. Prerequisites and Structure

You need a running Docker Engine, Docker Compose plugin v2, terminal, editor, and network access to pull base images initially. Choose a free host port (default **8088**). Examples use Linux containers; Docker Compose commands are identical across OSes, though file creation/renaming shell commands may vary.

~~~bash
docker version
docker compose version
docker info
~~~

Create the directory:

~~~text
compose-default-override-lab/
├── compose.yaml
├── compose.override.yaml
├── .env
└── api/
    ├── Dockerfile
    ├── .dockerignore
    └── app.py
~~~

**Run all Compose commands below from inside the `compose-default-override-lab` directory.** This avoids confusion with Compose searching parent directories or picking up another project.

#### 8.2. Write an API That Reads Environment Variables and Calls Redis

Contents of **api/app.py**:

~~~python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


CACHE_HOST = os.environ.get("CACHE_HOST", "cache")
CACHE_PORT = int(os.environ.get("CACHE_PORT", "6379"))


def ping_redis():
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

        redis_ok = ping_redis()
        if self.path == "/health":
            code = 200 if redis_ok else 503
            payload = {"status": "ok" if redis_ok else "unhealthy"}
        else:
            code = 200 if redis_ok else 503
            payload = {
                "app_mode": os.environ.get("APP_MODE", "unset"),
                "greeting": os.environ.get("GREETING", "unset"),
                "override_marker": os.environ.get("OVERRIDE_MARKER"),
                "redis_ok": redis_ok,
            }

        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    print("API listening on 0.0.0.0:8000", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

The program returns non-sensitive configuration information so we can inspect merge results. **Do not use this kind of environment-printing endpoint in applications with real credentials**. For sensitive data, never log secrets or the entire **os.environ**.

Contents of **api/Dockerfile**:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY app.py .

EXPOSE 8000
CMD ["python", "-u", "app.py"]
~~~

Contents of **api/.dockerignore**:

~~~text
.git/
__pycache__/
*.pyc
.venv/
.env
secrets/
~~~

**EXPOSE 8000** is only image metadata; it does not create a host port mapping. Inside the container, the API must bind **0.0.0.0** so Redis/network clients can connect over the container network address.

#### 8.3. Create `compose.yaml` — Base Configuration

~~~yaml
name: compose-default-override-lab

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
      APP_MODE: "base"
      GREETING: "Hello from compose.yaml"
      CACHE_HOST: cache
      CACHE_PORT: "6379"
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

volumes:
  redis_data:
~~~

Here:

- API and cache share the **default Compose project network**, so the API calls **cache:6379**.
- **APP_MODE=base** is the original value.
- **GREETING** and **CACHE_HOST/CACHE_PORT** are base keys; the override will **not delete** them just because it also defines an `environment` mapping.
- **depends_on: service_healthy** tells Compose to wait until Redis is healthy before creating the API.
- **redis_data** stores Redis data separately from the container lifecycle.
- **api does not have `ports` yet**, so the host machine **has no published port 8088** when using this file alone.

The lab Redis instance has no password for simplicity, but never run unauthenticated Redis on untrusted networks. Real systems require secrets, authentication, network controls, and proper backups.

#### 8.4. Create `compose.override.yaml` — Local Configuration

~~~yaml
services:
  api:
    environment:
      APP_MODE: "local-override"
      OVERRIDE_MARKER: "auto-loaded"
    ports:
      - "127.0.0.1:${HOST_PORT:-8088}:8000"
~~~

The override file does not redeclare **build**, **cache**, **healthcheck**, **depends_on**, or **volumes**, because those components are retained from base through merging.

Create **.env** alongside the two Compose files:

~~~dotenv
HOST_PORT=8088
~~~

When Compose interpolates **${HOST_PORT:-8088}** in the override, the host port becomes **8088** unless overridden by a shell environment value. Using **.env** here illustrates an **interpolation** source, **not** passing `HOST_PORT` into the container. In `app.py`, we do not read **HOST_PORT**.

**Important interaction:** Compose evaluates interpolation per file using input variable sources. If the shell already has **HOST_PORT=8099**, that value usually takes precedence over **HOST_PORT=8088** in `.env`; check **docker compose config** to see the final value. Do not put **COMPOSE_FILE** in the lab's `.env`, since the goal is to test auto-discovery.

### 9. Verify Before Creating Containers

From the directory containing both files, run sequentially:

~~~bash
docker compose config --quiet
docker compose config --services
docker compose config
~~~

**config --quiet** confirms Compose parses and validates the effective configuration; **config --services** lists **cache** and **api**; **config** prints the merged and interpolated configuration.

In the output, look for content equivalent to:

~~~yaml
services:
  api:
    environment:
      APP_MODE: local-override
      CACHE_HOST: cache
      CACHE_PORT: "6379"
      GREETING: Hello from compose.yaml
      OVERRIDE_MARKER: auto-loaded
    ports:
      - target: 8000
        published: "8088"
        host_ip: 127.0.0.1
        protocol: tcp
~~~

This is an **illustrative excerpt**, not a verbatim copy of the full output: Compose may reorder keys, render ports in normalized mapping form, add default fields, and format interpolated values differently across versions.

**Question to explain:** Why is **APP_MODE** set to **local-override** while **CACHE_HOST**, **GREETING**, **build**, **depends_on**, and **redis_data** still remain? Because mappings of the same service are merged: matching keys are overridden, and other keys are retained.

### 10. Compare with `-f` Pointing Only to the Base File

Do not create containers yet. Inspect the configuration when **specifying exactly one file**:

~~~bash
docker compose -f compose.yaml config --quiet
docker compose -f compose.yaml config --services
docker compose -f compose.yaml config
~~~

Expected result:

- **APP_MODE=base**.
- **GREETING** and **CACHE_HOST** are still present.
- **OVERRIDE_MARKER** is **absent** from the API environment.
- **No published port 8088** under the API service.
- Base named volume and healthcheck remain.
- The service list still includes API and Redis, since the lab override adds no new service.

**Why?** You passed **-f compose.yaml**. The CLI no longer automatically merges the neighboring **compose.override.yaml**. This is the core test of this lesson.

If you want the same result as auto-discovery while still using explicit **`-f`**:

~~~bash
docker compose -f compose.yaml -f compose.override.yaml config
~~~

The later file merges onto the earlier file, so `APP_MODE` becomes `local-override` and host port 8088 appears.

**`-f` order matters.** With:

~~~bash
docker compose -f compose.override.yaml -f compose.yaml config
~~~

**compose.yaml** is merged last, and duplicate keys like **APP_MODE** can be overwritten back to **base**. Do not swap file order arbitrarily. In addition, relative paths in merged files are generally resolved relative to the **directory of the base/first Compose file**, so swapping the first file can break build paths, bind mounts, or `env_file` in more complex projects.

**Practical rule:** put the **base** file first, **environment/override** files after, and inspect with **config** before running **up**.

### 11. Run the Lab with the Override Auto-Loaded

Once verified with **config**, start the entire stack **without `-f`**:

~~~bash
docker compose up -d --build
docker compose ps
docker compose logs --tail=40 api cache
~~~

After Redis and the API are healthy, call the API from the host:

~~~bash
curl http://127.0.0.1:8088/
curl http://127.0.0.1:8088/health
~~~

On Windows PowerShell, use **curl.exe** if **curl** is an alias. If the host port is busy or the shell variable `HOST_PORT` differs from 8088, use the actual port shown by **docker compose config** and **docker compose ps**, or adjust the variable source.

Expected main response:

~~~json
{
  "app_mode": "local-override",
  "greeting": "Hello from compose.yaml",
  "override_marker": "auto-loaded",
  "redis_ok": true
}
~~~

Here, **greeting** comes from base, **APP_MODE** and **OVERRIDE_MARKER** come from the override, and **redis_ok** proves Redis is still declared and reachable after merging.

You can verify directly inside the container:

~~~bash
docker compose exec api python -c "import os; print(os.environ['APP_MODE']); print(os.environ.get('OVERRIDE_MARKER')); print(os.environ['CACHE_HOST'])"
~~~

Expected output in order: **local-override**, **auto-loaded**, **cache**.

**A successful curl on 8088 alone does not prove `app.py` bound host port 8088.** The API still listens on **port 8000 inside the container**; Docker publishes **127.0.0.1:8088** on the host according to the override configuration.

### 12. What Happens If the Override File Is Removed from Default Discovery?

This step demonstrates that the override file is **discovered by name**, not permanently imported into `compose.yaml`.

**Only perform this in the lab directory.** Temporarily rename **compose.override.yaml** to **compose.local.yaml**; this is a custom name that is not auto-loaded:

~~~bash
# Linux/macOS (standard shell):
mv compose.override.yaml compose.local.yaml
~~~

Or in PowerShell:

~~~powershell
Rename-Item -LiteralPath .\compose.override.yaml -NewName compose.local.yaml
~~~

Now run:

~~~bash
docker compose config --quiet
docker compose config
~~~

Expected result: **APP_MODE=base**, no **OVERRIDE_MARKER**, and no published port 8088. **compose.local.yaml** still sits on the filesystem, yet **it is not automatically merged just because it sits next to the base file**.

If you want to merge that custom file:

~~~bash
docker compose -f compose.yaml -f compose.local.yaml config
~~~

Now the output shows **APP_MODE=local-override**, the marker, and the 8088 mapping again, because it was explicitly specified.

To return to default discovery, restore the filename:

~~~bash
# Linux/macOS:
mv compose.local.yaml compose.override.yaml
~~~

PowerShell:

~~~powershell
Rename-Item -LiteralPath .\compose.local.yaml -NewName compose.override.yaml
~~~

**Important:** The **docker compose config** commands in this step only evaluate configuration; **they do not alter running containers**. If the stack was previously started with port 8088, simply renaming the file and running **config** does not remove the port from the container. To apply the new configuration, run the corresponding **docker compose up -d**; Compose will recreate the service when port mappings or environment change. When testing file-selection behavior, distinguish **config output** from the **state of containers created previously**.

### 13. Environment-Specific Files: Why Use Explicit `-f` in CI?

In a real repository, you might have:

~~~text
project/
├── compose.yaml
├── compose.override.yaml
├── compose.ci.yaml
├── compose.prod.yaml
├── .env
└── api/
~~~

A consistent pattern:

| Environment | File Selection Command | Does Default Override Participate? |
|---|---|---|
| Developer local | **docker compose up -d** | Yes, if **compose.override.yaml** exists and `COMPOSE_FILE` is not altering the source |
| Verify standalone base | **docker compose -f compose.yaml config** | No |
| CI | **docker compose -f compose.yaml -f compose.ci.yaml up -d --build** | Does not auto-load `compose.override.yaml` |
| Staging | **docker compose -f compose.yaml -f compose.staging.yaml up -d** | Does not auto-load `compose.override.yaml` |
| Production | **docker compose -f compose.yaml -f compose.prod.yaml up -d** | Does not auto-load `compose.override.yaml` |

Example **compose.ci.yaml**:

~~~yaml
services:
  api:
    environment:
      APP_MODE: "integration-test"
      OVERRIDE_MARKER: "ci-explicit"
~~~

If CI does not need to reach the API from the host, **you do not need to add `ports`**: a test service on the same Docker network can call **http://api:8000**. If the CI runner must call it from the host, expose ports in **compose.ci.yaml** as needed with proper network restrictions.

**Do not rely on "CI probably doesn't have an override file."** When code is checked out, the override file may come along with the repository. Using an **explicit `-f` list** proves the exact intended CI configuration is merged. Also isolate project names and volumes per run so test data does not collide; for instance, use **docker compose -p ci-run-123 -f compose.yaml -f compose.ci.yaml up -d** for an isolated test project.

**Data note:** **docker compose down** keeps the project's named volumes by default. In CI with isolated test environments, teams can design dedicated cleanup, but never run **down -v** on a project holding data you need to preserve or when unsure which project is selected.

### 14. How Does `COMPOSE_FILE` Affect Commands Without `-f`?

An easily missed scenario: your terminal has the **`COMPOSE_FILE`** environment variable set, for example:

~~~text
COMPOSE_FILE=compose.yaml:compose.ci.yaml
~~~

On Unix-like systems with the default separator, this value represents a list of two Compose files. When you run **docker compose config** without **`-f`**, the CLI uses the list from **`COMPOSE_FILE`**, **not auto-loading `compose.override.yaml`** as you might have guessed.

**Do not set `COMPOSE_FILE` in both the shell and `.env` and forget precedence.** To inspect the effective configuration, run **docker compose config**; to investigate the selection source, inspect **`COMPOSE_FILE`** in the Compose execution environment and in `.env` if present.

Command to inspect the environment variable on Unix-like shells:

~~~bash
printenv COMPOSE_FILE
~~~

On Windows PowerShell:

~~~powershell
Get-Item Env:COMPOSE_FILE
~~~

If the variable does not exist, these commands print nothing or report that the item does not exist. **That is not a Docker Compose error**.

A **`.env`** file can contain:

~~~dotenv
COMPOSE_FILE=compose.yaml:compose.ci.yaml
~~~

on platforms using that separator. In that case, **even though the user did not type `-f`**, the Compose file list **has been explicitly specified via the environment**. Do not confuse this with the service-level **`env_file`** field. To avoid shell/OS differences in the main lab, we only put **HOST_PORT** in `.env` and omit `COMPOSE_FILE`.

### 15. Interpolation and Merging: Two Steps to Distinguish

Compose uses environment variables from the shell, `.env`, or **`--env-file`** to interpolate expressions like **${HOST_PORT:-8088}**. When merging multiple Compose files, interpolation expressions are evaluated per file before the final configuration is merged.

Base example:

~~~yaml
services:
  api:
    environment:
      APP_MODE: "${APP_MODE:-base}"
~~~

Override:

~~~yaml
services:
  api:
    environment:
      APP_MODE: "local-override"
~~~

Even if **`.env`** has **APP_MODE=from-dotenv**, the final merged result can still be **local-override**, because `environment.APP_MODE` from the override is selected last. An interpolated value in base does not mean "this key cannot be overridden."

Conversely, if the override only declares:

~~~yaml
services:
  api:
    environment:
      OVERRIDE_MARKER: "yes"
~~~

then **APP_MODE** from base is retained after interpolation.

**An interpolation variable source is not a YAML file to merge.** Running:

~~~bash
docker compose --env-file ./stage.env config
~~~

can change interpolated values; if **stage.env** does not define `COMPOSE_FILE` and you omit **`-f`**, Compose file selection still follows default discovery. If that env file does contain **`COMPOSE_FILE`**, file selection can change accordingly. When debugging, identify clearly whether the issue lies in **file selection**, **variable interpolation**, or **field merging**.

### 16. Relative Paths When Merging Multiple Files

With multiple Compose files in a single **`-f`** command, relative paths are normally resolved **relative to the directory of the base/first Compose file**, not relative to each individual override file's directory. This rule lets override files located elsewhere reference resources from a single consistent root.

Example:

~~~text
project/
├── compose.yaml
├── api/
│   └── Dockerfile
└── deploy/
    └── compose.ci.yaml
~~~

Command:

~~~bash
docker compose -f compose.yaml -f deploy/compose.ci.yaml config
~~~

If **deploy/compose.ci.yaml** specifies:

~~~yaml
services:
  api:
    build:
      context: ./api
~~~

then **./api** is normally resolved relative to **project/** (the base file's location), **not** **project/deploy/**. This commonly makes people think Compose "cannot find the Dockerfile" when files are merged in reverse order or when relative paths are written from the override directory.

**Exception to distinguish:** Newer mechanisms such as **`include`** have their own path context; do not blindly apply every rule of **`-f` merging** to every Compose feature. If your project uses `include` or `extends`, consult the documentation for your specific version and verify the result with **config**.

### 17. Project Name and Data Lifecycle When Changing the Compose File List

In the lab we set:

~~~yaml
name: compose-default-override-lab
~~~

The project name lets Compose scope its resource group, such as prefixing networks and named volumes by project. When using **`-p`** or **`COMPOSE_PROJECT_NAME`**, the project name can be overridden. Changing the project name can yield completely different containers/volumes even if the YAML barely changed.

If you run:

~~~bash
docker compose up -d
docker compose -f compose.yaml config
~~~

the second command merely **inspects a different configuration**; it does not clean up containers from the first **up**. If you proceed to run:

~~~bash
docker compose -f compose.yaml up -d
~~~

Compose can apply a configuration **without published ports** to the services in the same project. This causes expected disruption for host clients, though **it does not mean the override file was deleted**.

In CI or production, standardize on **the exact same `-f` list in the exact same order** for **config**, **up**, **ps**, **logs**, and **down** within each workflow so operators do not misread context. When using a different set of files, services defined only in an override may fall outside the current model, become orphans, or be affected by cleanup operations. Do not guess; verify the project name and service list before running state-changing commands.

**Volumes and secrets:** Changing the Compose file set can alter mounts, source paths, service membership, or port publishing. It does not automatically back up or protect data. For PostgreSQL/Redis volumes, check actual names and recovery policies before running cleanup. Never run **docker compose down -v** or **docker volume prune** just to "reset back to the base config."

### 18. Distinguishing Default Override from Other Reuse Mechanisms

| Mechanism | Meaning | Auto-Loaded Without `-f`? |
|---|---|---|
| **compose.override.yaml** | Default override file discovered by convention | **Yes**, when CLI uses corresponding auto-discovery |
| **`-f base -f other`** | Explicitly merges listed files in order | Does not rely on auto-discovery |
| **`COMPOSE_FILE`** | Specifies file list via environment | Uses the configured list |
| **`profiles`** | Enables/disables groups of services by profile | Does not automatically look for a `compose.profile.yaml` file |
| **YAML anchor / `x-` extension** | Reuses YAML fragments within one document | Does not read other files |
| **`extends`** | Inherits service config via supported mechanism | Does not replace naming/default auto-override |
| **`include`** | Brings other Compose models into config via explicit declaration | Does not auto-load every `.yaml` file in the directory |
| **`.env`** | Variable source for interpolation (and can hold CLI vars like `COMPOSE_FILE`) | Not a Compose YAML file |
| **`services.api.env_file`** | Supplies runtime variables to the container | Not a YAML list for merging |

The **compose.override.yaml** filename is a *convention over configuration* mechanism. Files like **compose.dev.yaml** and **compose.prod.yaml** are custom-named files; to use them, specify them explicitly via **`-f`**, **`COMPOSE_FILE`**, or an appropriate explicit reference.

### 19. Troubleshooting Real-World Scenarios

| Symptom | Possible Cause | How to Check / Fix |
|---|---|---|
| **docker compose up** opens port 8088 even though base doesn't declare it | **compose.override.yaml** was auto-loaded | Run **docker compose config**, inspect **ports**, check override file |
| **`-f compose.yaml`** loses `APP_MODE=local` | **`-f`** disabled auto-override | Add **-f compose.override.yaml** as the second file if desired |
| Renaming override to **compose.dev.yaml** stops it from applying | Custom names are not auto-discovered | Run **-f compose.yaml -f compose.dev.yaml** |
| Another person runs the same code and gets a different result | `COMPOSE_FILE`, `.env`/shell, `cwd`, plugin version, or override file differs | Record **config**, **version**, `cwd`, variable sources, and file list |
| CI accidentally enables debug mode | CI ran without **`-f`** and repo contains default override | Use an explicit CI file list and verify `config` before deploying |
| Changing host port in override results in both 8080 and 8088 | Two ports merged with different identities | Avoid adding port mappings in base if unneeded; use supported replace/reset |
| `environment` has keys from both base and override | `environment` mappings merge by key | Expected behavior; use `config` to check keys |
| A service appears even though it is not in base | Override file adds a new service | Check **config --services** and selected files |
| **Cannot locate Dockerfile** when merging files | Relative path resolved from base file/unexpected path | Check `-f` order and first file location |
| **docker compose config** differs from running containers | Files changed without running `up`/recreate | Run **docker compose up -d** to apply; distinguish model from runtime |
| Running in a subdirectory hits the wrong project | Compose traverses parent directories | Use proper `cwd` or explicit `-f` paths |
| **`COMPOSE_FILE`** is set, so override doesn't auto-merge | CLI already received a file list from the environment | Check `COMPOSE_FILE`, set `-f` intentionally |
| Changing project name makes Redis data "disappear" | Compose created/read a named volume under a different project | Check project name and volumes; never delete old volumes before checking |
| API healthcheck is healthy, but host `curl` fails | Base did not publish port or override wasn't loaded | Check **config ports**, **ps**, and application bind address |
| **docker compose down** doesn't clean up expected services | Wrong file set/project, orphans, or external resources | Verify exact file set/project before cleanup |

A short debugging sequence should follow this order:

1. **Verify `cwd`** and the intended repo/project.
2. **Check `-f`, `COMPOSE_FILE`**, and which default files exist.
3. **Run `docker compose config --quiet`** to check if the model is valid.
4. **Run `docker compose config --services`** to see which services actually participate.
5. **Run `docker compose config`** to inspect merged values: ports, environment, build, volumes, depends_on, healthcheck.
6. **Compare against an explicit `-f` config** to isolate the override's impact.
7. **Only then run `up`/`down`**, and verify runtime with **ps/logs/exec**.

### 20. Practice Exercises

**Exercise 1 — Predict loaded files.** A directory contains **compose.yaml**, **compose.override.yaml**, and **compose.ci.yaml**; the user runs **docker compose config** with no `COMPOSE_FILE`. Which files are used? **Answer:** base and default override; the CI file is not auto-loaded.

**Exercise 2 — Select a single file.** In that same directory, run **docker compose -f compose.yaml config**. Does port 8088 from the override appear? **Answer:** No, if base doesn't declare it; `-f` narrowed the file set to base only.

**Exercise 3 — Intentional merge.** Write a command to use base + CI without the local override. **Answer:** **docker compose -f compose.yaml -f compose.ci.yaml config**, then use the exact same file set for **up/down**.

**Exercise 4 — Predict `environment`.** Base has **APP_MODE=base**, **CACHE_HOST=cache**; override has **APP_MODE=debug**, **FEATURE_PREVIEW=true**. After merge, which variables remain? **Answer:** `APP_MODE=debug`, `CACHE_HOST=cache`, `FEATURE_PREVIEW=true`.

**Exercise 5 — Duplicated ports.** Base publishes **8080:8000**, override publishes **8088:8000**. Why isn't entry 8080 guaranteed to be removed? Prove it using **docker compose config** and propose organizing base without publishing the API port.

**Exercise 6 — Generate lab evidence.** Run three commands: **config**, **-f compose.yaml config**, and **-f compose.yaml -f compose.override.yaml config**. Record `APP_MODE`, `OVERRIDE_MARKER`, ports, Redis volume, and healthcheck in each output.

**Exercise 7 — Test naming convention.** Rename **compose.override.yaml** to **compose.local.yaml**, run `config` without `-f`, then run with **-f compose.yaml -f compose.local.yaml**. Explain the difference without confusing it with previously running container state.

**Exercise 8 — Diagnose `COMPOSE_FILE`.** Someone didn't type `-f`, yet CI still used **compose.ci.yaml**. How could that happen? Show how to check `COMPOSE_FILE` and `.env` sources, and then use explicit `-f` for control.

**Exercise 9 — Relative paths.** Base is at **project/compose.yaml**, override is at **project/deploy/compose.ci.yaml**, and the command is **-f compose.yaml -f deploy/compose.ci.yaml**. When the CI file has **build.context: ./api**, which directory is the relative path resolved against? **Guidance answer:** normally against the base/first file's directory **project/** under `-f` merging.

**Exercise 10 — Environment safety.** Why should Redis ports or debug secrets not be placed in a default override that CI/production could auto-load? Propose a naming and command convention for base, local, ci, and prod files with pre-deploy `config` checks.

### 21. Completion Checklist

- [ ] I know **compose.yaml** is the recommended default filename.
- [ ] I recognize **compose.yml** and legacy names **docker-compose.yml/yaml**.
- [ ] I understand **compose.override.yaml** can be auto-merged when no files are specified.
- [ ] I do not expect **compose.dev.yaml** or **compose.prod.yaml** to be read automatically.
- [ ] I know **-f compose.yaml** does not automatically add the default override.
- [ ] I know how to use **-f compose.yaml -f compose.override.yaml** for intentional merging.
- [ ] I know **`COMPOSE_FILE`** can alter file selection even without `-f`.
- [ ] I distinguish **`-f`**, **`--env-file`**, **`.env`**, and **`services.api.env_file`**.
- [ ] I know `environment` mappings merge by key, with later files overriding matching keys.
- [ ] I do not assume every list is completely replaced by a later file.
- [ ] I know **`ports`** can accumulate multiple mappings when merged and must be verified in the final config.
- [ ] I run **docker compose config**, **config --services**, and **config --quiet** before `up`.
- [ ] I completed the API+Redis lab and observed `APP_MODE`/port from the override.
- [ ] I distinguish **current effective config** from **containers created in an earlier invocation**.
- [ ] I control file sets and project names consistently in CI and production.
- [ ] I do not run **down -v** to fix file-selection mistakes and do not accidentally delete volume data.

To finish the lab, from inside **compose-default-override-lab** with the override filename restored:

~~~bash
docker compose down
~~~

This stops and removes Compose-managed containers and networks for the project, **preserving the named volume `redis_data` by default**. If you used a different **`-f`** or **`-p`** to create a separate test project, use that matching file set and project name when cleaning up. **Do not add `-v`** just to fix a configuration merge error because it can delete data you need to keep.

**Expected outcome:** You can explain why **docker compose** without **`-f`** usually loads both **compose.yaml** and **compose.override.yaml**, whereas **`-f`** or **`COMPOSE_FILE`** establishes an explicitly selected file set. You also know how to verify merges with **docker compose config**, design local overrides without leaking into CI/production, and prevent port, environment variable, network, or volume incidents caused by misunderstanding the effective Compose files.
