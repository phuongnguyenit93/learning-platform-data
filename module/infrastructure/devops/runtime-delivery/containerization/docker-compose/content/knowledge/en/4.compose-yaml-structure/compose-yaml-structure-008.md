# Distinguishing the Legacy `version` Field from Compose CLI Capabilities

In many long-standing Docker Compose projects, the top of the configuration file contains a line like `version: "3.8"` or `version: "2.4"`. Beginners often mistakenly assume that bumping this number unlocks new features, or that `version: "3.8"` means Docker Engine version 3.8 must be installed. Neither assumption reflects how modern Docker Compose actually works.

This lesson belongs to the **Compose YAML Structure** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The goal is to read and migrate legacy Compose configurations in a verifiable way, understand what actually determines runtime capabilities, and troubleshoot errors when using Compose to run multi-container applications with services, networks, volumes, environment variables, healthchecks, secrets, and dependencies.

## 1. Viewing a `version` Line in Context

Example legacy Compose configuration:

```yaml
version: "3.8"

services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8088:80"
    depends_on:
      - cache

  cache:
    image: redis:7-alpine
    volumes:
      - cache_data:/data

volumes:
  cache_data:
```

The `version: "3.8"` line used to tell older **`docker-compose`** binaries which Compose file format family matched their parser capabilities. However, modern **`docker compose` V2** parses files based on the **Compose Specification** implemented in that CLI release. The top-level `version` property is now considered **obsolete, purely informational, and ignored** for schema selection; the CLI may print a warning advising you to remove it.

Removing the `version` line alone does not delete services or alter images, networks, or volumes. As long as the rest of the configuration is valid for your Compose CLI, its meaning remains unchanged. However, removing `version` **does not guarantee** that an older CLI, older Docker Engine, or another deployment environment will support every option in the file.

For the example above, the modern Compose form can be written as:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8088:80"
    depends_on:
      - cache

  cache:
    image: redis:7-alpine
    volumes:
      - cache_data:/data

volumes:
  cache_data:
```

The only difference between the two examples is the `version` line. `services` and `volumes` stay intact; they describe the application model rather than an execution engine version number.

## 2. Brief History: File Formats V1, V2, V3, and the Compose Specification

| Concept | Era / usage | Meaning when reading modern projects |
| --- | --- | --- |
| **Compose file format V1** | Original format declaring services directly at the root without `services:` | Very old structure; may require conversion for modern CLIs. Do not assume “no `version`” always means V1. |
| **Compose file format 2.x** | E.g., `version: "2.4"`, processed by older `docker-compose` releases under 2.x rules | Reflects format history and the feature set of older parsers. |
| **Compose file format 3.x** | E.g., `version: "3.7"`, `"3.8"`; introduced to describe apps across deployment targets including Swarm | Does not mean every key in a 3.x file behaves identically in `docker compose up` and `docker stack deploy`. |
| **Compose Specification** | Unified model for modern Compose concepts | Modern CLIs support capabilities matching the **installed CLI version**, without using YAML's `version` value to pick an older schema. |

File format history and CLI software history are related, yet they are **two separate axes**. Compose V1 refers to the Python-based `docker-compose` tool generation; Compose V2 refers to the Go-based `docker compose` plugin generation. “File format 2.x” does not mean “Compose CLI V2”, and “file format 3.x” does not mean “Compose CLI V3”.

Today you should prefer the Compose Specification form, commonly placed in `compose.yaml`, with top-level keys such as `services`, `networks`, `volumes`, `configs`, `secrets`, plus `name` or other properties supported by your current CLI. The `version` property is no longer needed to declare a schema version.

Some older environments still use the **V1 `docker-compose` binary** or third-party tools with custom parsers. In such cases, deleting or modifying `version` might break compatibility with the legacy environment. To migrate safely, **check the actual CLI in local, CI, and deployment environments** before modifying files, then test against every target you must support.

## 3. Distinguishing Commonly Seen Kinds of “Versions”

Consider this example:

```yaml
version: "3.8"
services:
  db:
    image: postgres:16-alpine
```

Here `"3.8"` in `version` is a legacy Compose format label; `"16-alpine"` in `image` is the PostgreSQL image tag. Meanwhile, `docker compose version` returns the **Compose CLI software** version. They are not interchangeable.

| Information | How to check or where it appears | Question it answers |
| --- | --- | --- |
| `version` property in YAML | `version: "3.8"` | Does the file carry legacy format traces? Modern CLIs do not use this field to choose a schema. |
| Docker Compose CLI | `docker compose version` | What version of the plugin is parsing and executing Compose commands? |
| Docker CLI and Docker Engine | `docker version` | What are the Client/Server versions, and can the client talk to the daemon? |
| Docker context | `docker context show` | Which daemon (possibly remote) is the command targeting? |
| Image tag/digest | `image: postgres:16-alpine` or digest reference | Which image version/build is being used? |
| Project `name` | `name: demo` or `docker compose -p demo` | Which resource group will containers, networks, and volumes belong to? |
| Docker Engine API version | See Client/Server API details in `docker version` | Are client and daemon compatible for a given operation? |

Even with the exact same YAML file, two machines can behave differently due to **different Compose plugin versions, different daemons/OSes, different architectures, different environment variables, or unreachable registries**. Therefore, reading `version` in a file is never enough to judge whether a stack can run.

## 4. Where Are Execution Capabilities Determined?

A feature only works properly when all relevant layers meet its requirements:

```text
compose.yaml (keys and configuration values)
          │
          ▼
Docker Compose CLI/plugin
  - Reads YAML, interpolates env variables
  - Understands keys, validates Compose model
  - Builds requests to Docker Engine
          │
          ▼
Docker context / Docker Engine
  - Supports API, networks, volumes, containers...
  - Has permissions and resources to create stack
          │
          ▼
Images and actual runtime environment
  - Image exists, matches architecture
  - Ports, mounts, secrets, healthchecks work
  - Service is ready, not merely started
```

| Layer | Examples of failure causes | How to inspect |
| --- | --- | --- |
| **Compose CLI** | `develop` key, `include` syntax, or a newer option not supported by the installed plugin | `docker compose version`, `docker compose config --quiet`, docs for that exact plugin version. |
| **Daemon/deployment target** | Engine not running, socket permission denied, container cannot create network or mount | `docker context show`, `docker version`, `docker info`, `docker compose ps`, and error messages. |
| **Application and environment** | Host port already in use, missing env variable, image pull failure, unwritable volume, healthcheck unhealthy | `docker compose up -d`, `docker compose ps`, `docker compose logs`, and service config inspection. |
| **Other orchestrators** | `docker stack deploy` supports a different feature set than `docker compose up` | Identify the exact target command and check that tool's own documentation. |

**The Compose Specification describes a configuration model; it does not install features onto the host machine.** For example, a YAML field accepted by the Compose CLI does not guarantee a service will start, pass its healthcheck, receive secrets properly, or have matching permissions on volume data. Conversely, adding `version: "3.9"` to a file does not turn an old plugin into a new one.

### Example: `depends_on` and Healthcheck

Suppose you want service `api` to be created only after `db` reports healthy:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD: local-lab-only
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres"]
      interval: 5s
      timeout: 3s
      retries: 10

  api:
    image: alpine:3.20
    command: ["sh", "-c", "echo API started; sleep 3600"]
    depends_on:
      db:
        condition: service_healthy
```

This is a standalone example illustrating how Compose uses long-syntax `depends_on` and `healthcheck`; it is not a complete API application. With a modern Compose CLI supporting this syntax, `condition: service_healthy` makes Compose wait for `db`'s healthcheck to report healthy before creating/starting the dependent service. Verification still depends on actual container state. Switching to `depends_on: [db]` causes Compose to enforce creation/start ordering only, without waiting for the database to become ready for queries.

Older `docker-compose` parsers from the 3.x file format era might reject the `condition` configuration above, whereas modern plugins support it per the Compose Specification. **Adding or changing `version: "3.8"` is not a fix for compatibility errors.** Identify the actual tool and version on the target system.

*Security practice:* `POSTGRES_PASSWORD: local-lab-only` is strictly a public sample value for an isolated learning environment. In real projects, do not hardcode passwords in Compose files. Use secret-delivery mechanisms and credential management suited to your environment. Selecting a `version` number does nothing to increase secret security.

## 5. Verification Lab: Legacy File vs. Modern File

You will create **two equivalent configuration files** in a dedicated lab directory and let your installed Compose CLI verify them directly, without guessing feature support from a version number.

### Step 1 — Check Your Environment First

Run in a terminal with Docker:

```bash
docker --version
docker compose version
docker version
docker context show
```

On environments that might still have the legacy binary, you can also check:

```bash
docker-compose --version
```

If `docker-compose` does not exist, that is normal on systems with only the V2 plugin installed. If it does exist, read the output carefully: it may be the legacy V1 binary, a wrapper, or a compatibility shim. **Do not assume `docker-compose` and `docker compose` are the same program.** The tests in this lesson use `docker compose` syntax.

### Step 2 — Create the Legacy File

Save as `compose.legacy.yaml`:

```yaml
version: "3.8"
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8088:80"
    depends_on:
      - cache
  cache:
    image: redis:7-alpine
    volumes:
      - cache_data:/data
volumes:
  cache_data:
```

### Step 3 — Create the File Without `version`

Save as `compose.yaml`:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8088:80"
    depends_on:
      - cache
  cache:
    image: redis:7-alpine
    volumes:
      - cache_data:/data
volumes:
  cache_data:
```

Passing the same `-p compose-version-lab` option in subsequent commands ensures both files share one project name and avoid colliding with other projects on your machine.

### Step 4 — Test the Parser Without Creating Containers

```bash
docker compose -p compose-version-lab -f compose.legacy.yaml config --quiet
docker compose -p compose-version-lab -f compose.yaml config --quiet

docker compose -p compose-version-lab -f compose.legacy.yaml config --services
docker compose -p compose-version-lab -f compose.yaml config --services
```

Expected behavior with a modern Compose V2 plugin:

1. Both `config --quiet` commands succeed (exit code `0`), unless the local installation or syntax has an issue.
2. The CLI may emit a warning like `the attribute 'version' is obsolete` for `compose.legacy.yaml`, which is neither a running-service failure nor a Docker Engine error.
3. Both `config --services` commands list `web` and `cache`; display order is not the point of the test.

`docker compose config` validates and normalizes the Compose model according to the current parser's capabilities. It **does not** verify whether the registry has the images, port `8088` is free, Redis is ready, volume permissions are valid, or containers can execute. When viewing the full configuration with `docker compose config`, note that output may reveal sensitive environment variables and interpolated values; `--quiet` suits automated checks.

### Step 5 — Try Running the Modern File

Before running, make sure port `127.0.0.1:8088` is not in use by another app and your Docker context points to the intended lab daemon:

```bash
docker compose -p compose-version-lab -f compose.yaml up -d
docker compose -p compose-version-lab -f compose.yaml ps
docker compose -p compose-version-lab -f compose.yaml logs --tail=30
```

If successful, service `web` serves the Nginx page at `http://127.0.0.1:8088`; `cache` runs Redis inside the project's default network. This example uses short-syntax `depends_on` to illustrate startup ordering; the sample Nginx **does not use** Redis, so this is not meant to imply a fully integrated web-and-cache system.

When done:

```bash
docker compose -p compose-version-lab -f compose.yaml down
```

A standard `down` stops/removes containers and networks belonging to the project while **preserving** declared named volumes. Do not add `--volumes` unless you are certain the data inside the volume can be deleted. If you want to clean up images or volumes after class, inventory them separately and remove only verified resources.

*Reproducibility note:* tags like `stable-alpine` and `7-alpine` can point to newer image builds over time. In CI or integration testing requiring consistent results, consider pinning specific release tags or verified digests; once again, `version: "3.8"` does not solve this.

## 6. What Should You Do When Migrating Legacy Compose Files?

A migration workflow suitable for both laptops and CI:

1. **Inventory execution tools:** record `docker compose version`, `docker version`, and Docker context in local/CI; confirm whether any environment still uses `docker-compose` V1 or third-party parsers.
2. **Identify the target:** is the project run with `docker compose up`, deployed to Swarm via `docker stack deploy`, or handled by another tool? Do not assume one tool's support matrix applies to another.
3. **Read the existing file:** inspect `services`, `networks`, `volumes`, `configs`, `secrets`, `depends_on`, `deploy`, `profiles`, `healthcheck`, and environment variables. If it uses the ancient V1 format (lacking `services:`), restructure the file rather than just deleting one line.
4. **Remove `version` once all target environments support the Compose Specification:** remove only the obsolete field while keeping everything else unchanged; avoid combining image, volume, project name, and port edits at the same time so issues stay isolated.
5. **Validate syntax and configuration:** run `docker compose -f <filename> config --quiet` on every environment you must support. If using multiple `-f` files or profiles, test the exact real combinations.
6. **Test safely in a non-destructive environment:** run `up -d`, check `ps`, logs, healthchecks, networks, volumes, and variable interpolation. For databases or persistent data, take backups before modifying resources.
7. **Update documentation and pipelines:** standardize on consistent CLI syntax; pin target plugin/Engine versions when features or reproducibility require it; add a `config --quiet` step in CI to catch YAML errors early.

Simple CI check run inside the directory containing `compose.yaml`:

```bash
docker compose version
docker compose -f compose.yaml config --quiet
```

These two commands record the toolchain and catch configuration parsing errors. They do not replace integration tests that require a daemon, images, networks, secrets, and real data.

## 7. Common Errors and How to Isolate Them

| Symptom | Likely explanation | Resolution |
| --- | --- | --- |
| Warning `the attribute 'version' is obsolete` | Modern Compose V2 plugin ignores the legacy field | If legacy parsers are no longer needed, delete `version` and re-run `config --quiet`. |
| Added `version: "3.9"` yet feature still fails | A number in YAML does not upgrade Compose or the daemon | Check `docker compose version`, docs for that plugin version, and `config`/`up` output. |
| `unsupported config option` or `Additional property ... is not allowed` | Invalid YAML syntax, wrong key level, or current parser does not recognize field | Check indentation, key placement, CLI compatibility, and the exact command invoked. |
| Old `docker-compose` reads file while `docker compose` fails (or vice versa) | Two programs with different parsers and behaviors | Compare tool versions; pick a clear target and test migration per environment. |
| `config --quiet` succeeds yet `up -d` fails | Parser accepts configuration, but daemon/registry/port/mount fails | Check `docker version`, `docker context show`, logs, `up` error output, and resource permissions. |
| `depends_on` is present yet app connects to DB too early | Short syntax only orders startup, not DB readiness | Add a real healthcheck and `condition: service_healthy` if CLI supports it; apps should also retry. |
| `deploy` declared yet local behavior differs from expectations | Some `deploy` features depend on deployment mode and tool support | Check `docker compose up` support scope vs. Swarm; verify on actual runtime. |
| File works locally yet fails in CI | CI uses a different Compose/Engine/context, env vars, profiles, or Compose files | Safely print tool versions and context in logs; reproduce the exact `-f`, `-p`, `--profile` combination. |

Never debug by cycling `version` through `"2"`, `"3"`, `"3.8"`, and `"3.9"`. First determine **which CLI command and version are actually being invoked**, then read the error at the parser, daemon, or application layer.

## 8. Mastery Checklist

- [ ] Explain that `version: "3.8"` is a legacy file format artifact, not a Docker Engine version number.
- [ ] Distinguish Compose file formats V2/V3 from Compose CLI V1/V2.
- [ ] Know that modern Compose CLI V2 follows the Compose Specification and commonly warns that `version` is obsolete.
- [ ] Never rely on `version` to judge whether `profiles`, long-syntax `depends_on`, `develop`, `secrets`, or `deploy` will work.
- [ ] Check plugin version with `docker compose version` and daemon connectivity with `docker version`.
- [ ] Use `docker compose config --quiet` to validate configuration without starting containers.
- [ ] Verify runtime behavior with `up`, `ps`, logs, healthchecks, and data access when operating multi-container apps.
- [ ] Before removing the legacy field in a project, verify CI/production environments no longer depend on an older parser.
- [ ] Clearly distinguish `docker compose up` from `docker stack deploy` and do not expect identical behavior across every property.

**Self-check question:** A file contains `version: "3.8"`, long-syntax `depends_on`, and `healthcheck`. On machine A a newer Compose plugin runs it fine, while on machine B an older `docker-compose` binary reports `condition` is unsupported. Should you change `version` to `"3.9"`? **No.** Inspect and standardize the tool reading the file (or adapt the configuration for the legacy target), re-verify with `config`, and test in practice.

**Conclusion:** `version` is a legacy configuration field; available Compose capabilities result from the combination of **Compose CLI/plugin, Docker Engine, deployment target, and each service's runtime conditions**. Understanding this boundary lets you read legacy files, migrate to the Compose Specification, and validate stacks systematically instead of relying on a number at the top of a YAML file.
