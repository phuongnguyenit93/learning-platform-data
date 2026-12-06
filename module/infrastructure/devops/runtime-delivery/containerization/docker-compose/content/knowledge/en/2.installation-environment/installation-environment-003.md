# Distinguishing `docker compose` from `docker-compose` in Legacy Documentation

## Objectives and Context

When reading Docker Compose guides written years ago, you often see `docker-compose up -d`, whereas current Docker documentation uses `docker compose up -d`. Both aim to run a multi-container application from a Compose file, yet **the way the command is invoked reflects different installation methods and tool generations**. This difference affects installation, CI/CD scripts, container naming, and certain compatibility flags.

After this lesson, you will be able to recognize commands in legacy documentation, check which Compose is installed on a machine, translate common commands to modern syntax, and handle issues that arise during migration.

## 1. How Do the Two Invocations Actually Differ?

| Criterion | `docker compose` (with a space) | `docker-compose` (with a hyphen) |
| --- | --- | --- |
| How it runs | Subcommand of the `docker` CLI, typically via the Compose CLI plugin | Separate executable program or compatibility command/alias |
| Historical link | Standard syntax since Compose V2 (Go); Compose V5 continues using this syntax | Original syntax of Compose V1 (Python), common in older docs |
| Common installation | Bundled with Docker Desktop; on Linux via `docker-compose-plugin` | Legacy V1, newer standalone binary, or an alias depending on environment |
| How to check | `docker compose version` | `docker-compose version` or `docker-compose --version` |
| Recommended for new docs and scripts | **Yes** | Use only when a project environment requires compatibility |

**Key takeaway:** seeing the string `docker-compose` is **not enough to conclude V1 is running**. Docker still provides a standalone installation for compatibility, and some environments configure an alias redirecting the hyphenated command to modern Compose. Always check the **actual running version** before diagnosing issues.

Brief history:

- **Compose V1:** written in Python, invoked as `docker-compose`. Docker has ended maintenance for V1.
- **Compose V2:** written in Go, integrated into the Docker CLI as `docker compose`; uses the Compose Specification.
- **Compose V5:** released in 2025, continues using `docker compose` with CLI behavior equivalent to V2, adding an official Go SDK. Therefore, docs stating “use V2 syntax” remain accurate at the command level even if the machine reports V5.

Do not confuse **the Compose tool version** (V1, V2, V5) with **the `version: "3.8"` value in YAML**: the `version` key is a relic of older Compose file formats, not the running CLI version.

## 2. Checking the Environment Before Following a Guide

Run in a terminal with Docker CLI installed:

~~~bash
docker --version
docker compose version
docker-compose version
~~~

Interpreting the results:

| Observation | Appropriate conclusion | Action |
| --- | --- | --- |
| `docker compose version` prints `Docker Compose version v2.x` or `v5.x` | Modern Compose is available | Use `docker compose ...` |
| `docker-compose version` reports `1.29.2` or `docker-compose version 1.x` | Legacy Compose V1 is present | Plan migration to modern Compose |
| Both run, and `docker-compose` also prints a newer version | Standalone binary or compatibility alias may exist | Prefer standardizing scripts to `docker compose` |
| `docker compose` reports “is not a docker command” | Current Docker CLI cannot find the Compose plugin | Install or fix the Compose plugin location |
| `docker-compose` reports “command not found”/“not recognized” while `docker compose` works | No separate `docker-compose` executable exists | Update the invocation in legacy docs/scripts |
| `docker compose` works, but `up` reports no connection to Docker daemon | CLI/Compose is installed; Docker Engine is stopped or context is unreachable | Check Docker Engine and Docker context |

Illustrative example output (exact versions depend on machine):

~~~text
$ docker compose version
Docker Compose version v5.x.x

$ docker-compose version
docker-compose version 1.29.2, build ...
~~~

These are **two programs that can coexist**. `docker --version` only shows the Docker CLI version and does not prove Compose is installed.

### Installing Compose by environment

- **Windows/macOS with Docker Desktop:** Docker Desktop usually includes Compose already; try `docker compose version` first.
- **Linux with Docker Engine and Docker CLI:** install the Compose plugin from the official Docker repository. On Ubuntu/Debian with the Docker repository configured, typically run:

~~~bash
sudo apt-get update
sudo apt-get install docker-compose-plugin
docker compose version
~~~

Package installation commands depend on the distribution and configured repositories. For Fedora/RHEL and RPM-based systems, refer to the corresponding plugin guide. The hyphenated standalone build still exists for compatibility needs, but it is not Docker's recommended default.

> **Note:** `docker plugin install` is the mechanism for installing *Docker Engine plugins*, **not** the command to install the Compose CLI plugin. Avoid confusing the two when seeing the word “plugin”.

## 3. Translating Common Commands in Legacy Documentation

Assume the project directory contains `docker-compose.yml` or `compose.yaml`:

| In legacy documentation | Modern syntax | Purpose |
| --- | --- | --- |
| `docker-compose up -d` | `docker compose up -d` | Create/start services in the background |
| `docker-compose up --build` | `docker compose up --build` | Build images as needed and start |
| `docker-compose down` | `docker compose down` | Stop and remove project containers/networks |
| `docker-compose ps` | `docker compose ps` | List project containers |
| `docker-compose logs -f web` | `docker compose logs -f web` | Follow logs of the `web` service |
| `docker-compose exec web sh` | `docker compose exec web sh` | Open a shell in a running service container |
| `docker-compose run --rm web sh` | `docker compose run --rm web sh` | Create a container for a one-off task |
| `docker-compose build` | `docker compose build` | Build images for services |
| `docker-compose pull` | `docker compose pull` | Pull images |
| `docker-compose config` | `docker compose config` | Merge, interpolate, and validate config |
| `docker-compose -f docker-compose.yml up` | `docker compose -f docker-compose.yml up` | Explicitly specify the Compose file |
| `docker-compose -p demo up -d` | `docker compose -p demo up -d` | Set a stable project name |

For most common commands, replacing `docker-compose` with `docker compose` is a solid starting point. However, **do not blindly run a global search-and-replace across an entire repository without testing**: some V1 flags have changed or are no longer supported.

For example, the V1 command:

~~~bash
docker-compose scale web=3
~~~

is normally written in modern syntax as:

~~~bash
docker compose up -d --scale web=3
~~~

Note that scaling can conflict with fixed host ports or `container_name` in YAML; that is a service configuration issue, not merely caused by removing the hyphen.

## 4. Reading Legacy YAML Files with Modern Compose

Two independent things often appear together in an older tutorial:

1. **Program name:** `docker-compose` (hyphenated).
2. **Configuration filename/content:** `docker-compose.yml`, sometimes starting with `version: "3"` or `version: "3.8"`.

Modern Compose prefers `compose.yaml` (or `compose.yml`), yet **still accepts `docker-compose.yml` and `docker-compose.yaml`** for compatibility. You do not need to rename the file just to use `docker compose`.

Example from legacy documentation:

~~~yaml
version: "3.8"
services:
  web:
    image: nginx:alpine
    ports:
      - "8080:80"
~~~

With modern Compose, most of the configuration above can be written as:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "8080:80"
~~~

Modern Compose is based on the **Compose Specification**; the top-level `version` key is historical, does not determine which feature set the CLI enables, and may emit an “obsolete” warning. You can remove that key when standardizing YAML, while still verifying the actual config and any incompatible properties. Very old *Compose file v1* formats (without a `services:` key) must be restructured rather than merely renaming the command.

Validate a legacy file without renaming it:

~~~bash
docker compose -f docker-compose.yml config
docker compose -f docker-compose.yml config --quiet
~~~

The first prints the merged/interpolated configuration; the second only checks validity and returns an exit code. With multiple files, preserve the `-f` order because later files can override values from earlier ones:

~~~bash
docker compose -f compose.yaml -f compose.override.yaml config
~~~

## 5. Hands-On Example: Same Stack, Two Invocations

Create the following `compose.yaml` file in a test directory. The stack includes Nginx, Redis, a volume for Redis data, and a healthcheck for Redis:

~~~yaml
name: compose-command-demo

services:
  web:
    image: nginx:alpine
    ports:
      - "8080:80"

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5

volumes:
  redis_data:
~~~

Compose automatically creates a default network for the project; services on that network can resolve each other by service name such as `web` and `cache`. This example uses two independent services to observe Compose behavior; Nginx is not configured to connect to Redis here.

Commands used with modern Compose:

~~~bash
# Preview the configuration before creating resources
docker compose config

# Start the stack
docker compose up -d

# View status and healthcheck
docker compose ps

# Check Redis from inside the cache container
docker compose exec cache redis-cli ping

# View logs for a service
docker compose logs --tail=30 cache

# Stop and remove project containers and network
docker compose down
~~~

If Redis is working, `redis-cli ping` returns `PONG`; visiting `http://localhost:8080` after the stack starts displays the default Nginx page (assuming port 8080 is free). The volume named `redis_data` is **not removed** by a normal `docker compose down`.

A legacy guide might describe the same workflow using `docker-compose config`, `docker-compose up -d`, `docker-compose ps`, and `docker-compose down`. The core operational semantics are similar; exact compatibility depends on the actual executable version.

**Be careful with data:** `docker compose down --volumes` (or `down -v`) also deletes named volumes managed by the project; never use that flag merely to “clean up” an environment containing data you need to keep.

## 6. Differences to Check When Upgrading from Compose V1

### 6.1. Auto-generated container names: underscores become hyphens

Suppose the project is `shop` and the service is `web`:

~~~text
Compose V1:       shop_web_1
Compose V2/V5:    shop-web-1
~~~

If a CI script directly runs `docker logs shop_web_1`, switching to modern Compose may cause the script to fail to find the container. Prefer targeting via **service and project** APIs:

~~~bash
docker compose -p shop logs web
docker compose -p shop exec web sh
docker compose -p shop ps
~~~

When you temporarily need to preserve the old naming format, modern Compose provides `--compatibility`:

~~~bash
docker compose --compatibility -p shop up -d
~~~

This option helps retain underscore-separated container names, **but does not guarantee that every difference between V1 and newer versions disappears**. Plan to update scripts to use service names rather than relying on concrete container names.

### 6.2. The first startup after switching may recreate containers

When changing the tool managing an existing running project, modern Compose may recreate containers to update their names and internal state, even when `--compatibility` is used. Therefore:

- Test the migration plan in a staging/test environment before applying it to stacks with live data/users.
- Verify `name:`, `-p`, or `COMPOSE_PROJECT_NAME` so you target the right project.
- Verify volumes are attached to the right places and prepare backups of critical data.
- Check `docker compose config`, environment variables, host ports, and healthchecks.
- Avoid interleaving V1 and V2/V5 to manage the same project during migration.

### 6.3. Flags, environment variables, and interpolation

Some legacy commands/flags such as `docker-compose scale` and `docker-compose rm --all` do not map verbatim to the new CLI. Certain V1 environment variables (for example `COMPOSE_HTTP_TIMEOUT`) also no longer take effect in modern Compose. Additionally, string interpolation involving `$`, quotes, and `.env` variables can differ in edge cases.

During an upgrade, use `docker compose config` to inspect the final resolved values before running `up`. Pay special attention to credentials, host/port values, bind mount paths, and values containing `$`. Do not expose real secrets in publicly shared outputs.

## 7. Troubleshooting When Following Legacy Guides

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `docker-compose: command not found` | No `docker-compose` binary/alias present | Try `docker compose version`; if it works, update the script syntax |
| `docker: 'compose' is not a docker command` | Missing Compose CLI plugin or Docker CLI does not recognize it | Install the plugin per Docker docs and re-check the version |
| `Cannot connect to the Docker daemon` | Docker Engine is not running or wrong context selected | Start Engine/Desktop; check `docker context ls` and `docker info` |
| Config warns that `version` is obsolete | YAML contains the historical file format version key | Remove the `version` key when standardizing, then run `docker compose config` |
| Script looks for `shop_web_1` but Compose creates `shop-web-1` | Container naming convention changed from V1 to modern Compose | Use service-based commands or update the script; `--compatibility` is only temporary |
| `no configuration file provided` | Running in the wrong directory or file name is not recognized by Compose | Use `-f path/to/docker-compose.yml` or change to the right directory |
| Port 8080 is occupied when running the example | Another process/container is using the host port | Change the left side of the `8080:80` mapping to a free port and retry |
| `docker compose config` reports missing variables | Shell or `.env` does not provide required interpolation variables | Create/provide the environment variables expected by the config and re-check |

## 8. Process for Migrating a Legacy Tutorial to a Modern Machine

1. **Confirm executability:** `docker compose version` must succeed; check Docker Engine with `docker info` if you plan to launch containers.
2. **Keep application content unchanged initially:** if the file is named `docker-compose.yml`, you can run `docker compose -f docker-compose.yml ...` directly.
3. **Update common Compose commands:** convert `docker-compose up/down/ps/logs/exec/config` to `docker compose ...`; review legacy flags individually.
4. **Validate file and variables:** run `docker compose -f docker-compose.yml config`, reviewing interpolated values and warnings.
5. **Check runtime impact:** project name, container names, volume names, port mappings, data, and service dependencies/healthchecks.
6. **Test in development/testing:** use `up -d`, `ps`, `logs`; update CI scripts and new documentation to use the same invocation.
7. **Apply to shared environments only after stability is confirmed**, especially where stateful volumes exist.

**Practical rule:** in new documentation and automation, write `docker compose`; when encountering `docker-compose` in legacy guides, treat it as a signal to check the version, then convert the syntax and verify differences rather than assuming every command is strictly identical.

## References

- Docker Docs — [FAQ: difference between `docker compose` and `docker-compose`](https://docs.docker.com/compose/support-and-feedback/faq/).
- Docker Docs — [History of Compose: V1, V2, V5, and file format versions](https://docs.docker.com/compose/intro/history/).
- Docker Docs — [Compose installation methods](https://docs.docker.com/compose/install/) and [installing the Compose plugin on Linux](https://docs.docker.com/compose/install/linux/).
- Docker Docs — [Standalone (legacy) and `docker-compose` syntax](https://docs.docker.com/compose/install/standalone/).
- Docker Docs — [`docker compose` command and options](https://docs.docker.com/reference/cli/docker/compose/), [how Compose finds configuration files](https://docs.docker.com/compose/intro/compose-application-model/).
- Docker Blog — [Compose V2: container naming changes and migration from V1](https://www.docker.com/blog/announcing-compose-v2-general-availability/).
