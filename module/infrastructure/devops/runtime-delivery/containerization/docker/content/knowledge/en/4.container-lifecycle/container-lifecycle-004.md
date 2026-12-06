# Naming, Identifying, and Filtering Containers with `docker ps`

When a Docker host holds dozens or hundreds of containers, the first operational questions are usually: **which containers are running, which have stopped, which name belongs to which application, and how do I find the exact container to act on?** Docker provides the `docker ps` command to inspect container lists and filters to narrow results by status, name, ID, label, image, network, and other attributes.

This lesson belongs to the **Container Lifecycle** section of the Docker module. After completing it, you will be able to name containers intentionally, distinguish names from IDs, read the columns displayed by `docker ps`, locate running or stopped containers, combine filters, and use the output for incident diagnostics. These skills connect directly to running Docker Engine, deploying with Compose, monitoring resources, and troubleshooting operational issues.

## 1. Name, ID, and Image: Three Distinct Concepts

A container has several identifying attributes:

| Attribute | Example | Meaning | Does it change? |
| --- | --- | --- | --- |
| **Container name** | `shop-api-dev` | Human- and script-friendly name | Can be changed with `docker rename`; the name can be reused after removing the container |
| **Container ID** | `4f3e2d1c0b9a...` | Identifier assigned by Docker upon container creation | Unchanged across restart/rename; recreated containers receive new IDs |
| **Image reference** | `nginx:stable-alpine` | Image used as the base to create the container | Multiple containers can share one image; a tag is not a container identifier |
| **Label** | `app=shop`, `env=dev` | Key/value metadata for grouping and filtering | Attached at container creation; cannot be modified directly on an existing container |

One **image** can spawn many **containers**. Each container is an object with its own ID, name, configuration, state, and lifecycle. Therefore, seeing two rows sharing `IMAGE=nginx:stable-alpine` **does not mean** there is only one container.

### Container name

If `--name` is omitted at creation time, Docker normally auto-generates a readable name such as `happy_turing`. For smooth operations, assign meaningful names: `shop-api-dev`, `shop-db-test`, `billing-worker-1`.

```bash
# Create a container with a specific name:
docker run -d --name shop-api-dev nginx:stable-alpine

# Operate by name:
docker logs shop-api-dev
docker stop shop-api-dev
docker start shop-api-dev

# Remove the container after stopping:
docker stop shop-api-dev
docker rm shop-api-dev
```

Container names must be **unique within the scope of a Docker daemon** at any given time. If `shop-api-dev` already exists, `docker run --name shop-api-dev ...` reports a **conflict**, even if the old container is in the `exited` state. The name is only freed when the old container is removed or renamed.

You can rename a container without recreating it:

```bash
docker rename old-container new-container
```

Replace `old-container` and `new-container` with actual names. Renaming preserves the **container ID** and does not change the image or refresh data. However, scripts, monitoring checks, or configs referencing the old name may need updating.

### Container ID

Docker assigns a **full ID** at container creation, commonly represented as a 64-character hexadecimal string. `docker ps` displays a **shortened ID** by default for readability; `--no-trunc` prints the full string.

```bash
docker ps
docker ps --no-trunc
docker inspect --format '{{.Id}}' shop-api-dev
```

Docker commands generally accept a **unique ID prefix** sufficient to distinguish the container within the daemon, or the container name. If multiple IDs share the same prefix, more characters must be supplied.

IDs are useful when tracing an exact container instantiation. For instance, if a deployment platform removes `shop-api-dev` and creates a new container with the same name, the new container has a **different ID**. This is an important distinction when correlating logs, events, and incidents across the container lifecycle.

## 2. Reading `docker ps` Output

Two fundamental commands:

```bash
docker ps
docker ps -a
```

- `docker ps` (equivalent to `docker container ls`) shows **active** containers by default; this is the usual command to see running containers.
- `docker ps -a` (or `docker container ls --all`) shows **all containers** managed by the current Docker daemon, including `created`, `exited`, and other states.

Common columns:

| Column | Interpretation | Example |
| --- | --- | --- |
| `CONTAINER ID` | Shortened ID | `4f3e2d1c0b9a` |
| `IMAGE` | Image reference recorded for the container | `nginx:stable-alpine` |
| `COMMAND` | Configured startup command, often truncated | `\"nginx -g ...\"` |
| `CREATED` | When the container was **created** | `3 minutes ago` |
| `STATUS` | Current status and timing/exit code info | `Up 2 minutes`, `Exited (7) 10 seconds ago` |
| `PORTS` | Exposed ports and published mappings shown by Docker | `127.0.0.1:18080->80/tcp` |
| `NAMES` | Container name | `shop-api-dev` |

**`CREATED` differs from `STATUS`.** A container could have been created yesterday, yet restarted via `docker start` only one minute ago. In that case, creation time and current uptime do not match.

**`Up` does not mean the application is healthy.** It only indicates that the container/process is active. The application may not be ready for requests yet or may be returning errors. Tracking application health requires health checks, logs, metrics, and actual probing.

### States to recognize

| State | Practical meaning |
| --- | --- |
| `created` | Container object created, execution has not started |
| `running` | Main process inside the container is running |
| `paused` | Processes have been frozen by the pause mechanism |
| `restarting` | Docker is attempting a restart under its restart mechanism |
| `exited` | Main process has terminated; may have succeeded or failed |
| `dead` | Abnormal state when Docker has not been able to clean up the container properly |
| `removing` | Container is currently in the process of being removed |

The `STATUS` column prints human-friendly strings like `Up 5 minutes` or `Exited (1)`; the `status` filter expects logical status values like `running` or `exited`. Do not pass the literal string `Up 5 minutes` into `status=...`.

## 3. Hands-On Lab: Creating a Filterable Group of Containers

These examples use a Docker CLI connected to a Docker Engine authorized to run Linux containers and able to pull images from a registry. Names are prefixed with `pslab-` for easy identification and cleanup. Neither Kubernetes nor Compose is needed for this lab.

### Step 1: Create two running web containers

```bash
docker run -d --name pslab-web-dev \
  --label training=ps-lab \
  --label role=web \
  --label env=dev \
  -p 127.0.0.1:18080:80 \
  nginx:stable-alpine

docker run -d --name pslab-web-stage \
  --label training=ps-lab \
  --label role=web \
  --label env=stage \
  nginx:stable-alpine
```

Container `pslab-web-dev` publishes its HTTP port via `127.0.0.1:18080` on the host; container `pslab-web-stage` publishes no port to the host. Both carry labels `training=ps-lab` and `role=web`; the `env` label differs to support querying. Port `127.0.0.1:18080` is reachable only over host loopback per the declared mapping, provided no other network condition or proxy alters the path.

### Step 2: Create three containers in different states

```bash
# Create without starting: created state.
docker create --name pslab-pending \
  --label training=ps-lab \
  busybox:stable sh -c 'echo waiting'

# Command exits successfully: exited state, code 0.
docker run --name pslab-ok \
  --label training=ps-lab \
  busybox:stable sh -c 'echo ok'

# Command fails intentionally: exited state, code 7.
docker run --name pslab-fail \
  --label training=ps-lab \
  busybox:stable sh -c 'echo failed >&2; exit 7'
```

**Note:** the final command intentionally returns exit code `7`; this is not a typo in the documentation. If your terminal is configured to abort scripts on non-zero exit codes, run the commands one by one or isolate the failing-container step from automated scripts.

### Step 3: Compare listing outputs

```bash
docker ps
docker ps -a
docker ps -a --filter 'label=training=ps-lab'
```

Expected results:

| Container | Expected state | In `docker ps`? | In `docker ps -a`? |
| --- | --- | --- | --- |
| `pslab-web-dev` | `running` | Yes | Yes |
| `pslab-web-stage` | `running` | Yes | Yes |
| `pslab-pending` | `created` | No | Yes |
| `pslab-ok` | `exited` (0) | No | Yes |
| `pslab-fail` | `exited` (7) | No | Yes |

Displayed timestamps and IDs will vary across runs. If a web container exited on its own, inspect `docker ps -a` and `docker logs pslab-web-dev` to determine why. When repeating the lab, remove the old `pslab-` containers first to avoid name-conflict errors.

## 4. Filtering by Name and ID

### Filter by name

```bash
# Name containing substring pslab-web: may return both web containers.
docker ps --filter 'name=pslab-web'

# Exact match using the regex filter supported by Docker CLI for name.
docker ps -a --filter 'name=^/pslab-web-dev$'
```

With the `name` filter, Docker can perform **substring matching**; thus `name=api` may return `shop-api-dev`, `shop-api-stage`, and `legacy-api`. When targeting a single container, use its full name, an appropriate exact-match pattern, or verify the output before issuing state-changing commands.

Note the leading `/` in `^/pslab-web-dev$`: this matches the container's internal name format as exposed by the Docker filter, **not** a file or directory path inside the container.

### Filter by ID

```bash
# View full container ID:
docker inspect --format '{{.Id}}' pslab-web-dev

# Replace <id-prefix> with an actual ID prefix:
docker ps -a --filter 'id=<id-prefix>'
```

The `id` filter helps locate a specific object when logging or monitoring records an ID. It does not track a *service* across fresh deployments, because every recreated container gets a new ID.

### Filter by source image

```bash
docker ps -a --filter 'ancestor=nginx:stable-alpine'
```

`ancestor` finds containers created from the specified image **or matching descendant images**. This lets you audit containers from the same image family without knowing each container's name. Distinguish a container's image reference from tags currently present in the local image store: tags can be reassigned, so for accurate release tracing, inspect the image ID/digest via `docker inspect` or your release management system.

## 5. Filtering by Status, Exit Code, and Health Check

### Running or exited containers

```bash
# Running containers:
docker ps --filter 'status=running'

# Containers in created state:
docker ps -a --filter 'status=created'

# All exited containers:
docker ps -a --filter 'status=exited'

# Only containers that exited with code 7:
docker ps -a --filter 'exited=7'
```

**`status=exited` and `exited=7` are not equivalent.** The `status` filter selects the overall lifecycle status; the `exited` filter selects the **exit code** of exited containers. In the lab, `pslab-fail` should appear for `exited=7`, whereas `pslab-ok` has code `0`.

If a container does not show up in `docker ps`, the first thing to try is **`docker ps -a`**. Disappearing from the default list does not mean the container was deleted.

### Health check filtering

```bash
docker ps --filter 'health=healthy'
docker ps -a --filter 'health=unhealthy'
```

The `health` filter is only useful when containers have a `HEALTHCHECK` configured in the image or via startup flags. Health status may be `starting`, `healthy`, `unhealthy`, or `none` depending on configuration. The two lab web containers are **not guaranteed** to have a health check; hence querying `health=healthy` may return no containers.

Distinguish:

- `running`: the main process is alive.
- `healthy`: the probes defined by the health check configuration are passing.
- **Application business readiness**: still requires evaluating proper endpoints, dependencies, and operational goals; a simple health check does not replace system monitoring.

## 6. Filtering by Label to Manage by Application and Environment

Names are often chosen by humans and can change; **labels** provide a more structured way to group containers by application, environment, or owning team.

```bash
# Has the training label regardless of value:
docker ps -a --filter 'label=training'

# Only containers from the lab:
docker ps -a --filter 'label=training=ps-lab'

# Only the dev environment:
docker ps -a --filter 'label=env=dev'

# Only running web/lab containers:
docker ps \
  --filter 'label=training=ps-lab' \
  --filter 'status=running'
```

In the last command, two **different filter keys** (`label` and `status`) are combined to narrow the results. With multiple values of the **same filter type**, Docker applies per-filter combination rules; verify actual results rather than assuming every `--filter` pair is always intersected with the exact same logical operator. For example, to match `running` **or** `exited`, you can repeat the status filter:

```bash
docker ps -a --filter 'status=running' --filter 'status=exited'
```

Labels are assigned via `--label key=value` at container creation or through management tool configuration. Do not put passwords, tokens, or sensitive information into labels, because metadata can be exposed through the API/CLI, logs, or observability tools.

## 7. Other Useful Filters for Incident Troubleshooting

| Filter | Example | Effect |
| --- | --- | --- |
| `before` | `docker ps -a --filter 'before=pslab-web-stage'` | Containers **created before** the reference container |
| `since` | `docker ps -a --filter 'since=pslab-web-dev'` | Containers **created after** the reference container |
| `network` | `docker ps --filter 'network=bridge'` | Containers attached to the specified network |
| `volume` | `docker ps -a --filter 'volume=my-data'` | Containers with a matching volume or mount per Docker's filter |
| `publish` | `docker ps --filter 'publish=80'` | Containers publishing the specified port; protocol can be included if needed |
| `expose` | `docker ps --filter 'expose=80'` | Containers exposing the matching port |

The `before` and `since` filters compare **container creation order**, not the most recent start time or arbitrary calendar dates. They require a reference container currently known to the Docker daemon.

`publish` and `expose` differ: an application can declare or expose a port inside the container yet **not publish** it to the host. Use the following command to inspect the actual port mappings of a specific container:

```bash
docker port pslab-web-dev
```

In the lab, the output maps container port `80/tcp` to host `127.0.0.1:18080`. Do not conclude an application is actually serving requests merely from a port mapping; verify further with an HTTP request, logs, or health checks.

## 8. Customizing Output Formatting

Beyond filtering lists, `docker ps` supports concise output for quick reading or script integration.

### Displaying IDs, counts, and full details

```bash
# IDs of running containers (one ID per line):
docker ps -q

# IDs of all containers, including stopped ones:
docker ps -aq

# Do not truncate IDs or length-limited fields:
docker ps -a --no-trunc

# Show writable layer size and virtual size:
docker ps -a --size

# Show the most recently created container, including stopped ones:
docker ps -a --latest

# Show up to the 3 most recently created containers:
docker ps -a --last 3
```

**Pay special attention to `-q`:** `docker ps -q` does not return IDs of stopped containers; to get all of them, use `docker ps -aq`. In operational scripts, forgetting `-a` frequently misses failed containers or containers needing cleanup.

The `SIZE` value in `docker ps -s` reflects data written in the container's writable layer alongside virtual size related to the image. It is **not** total volume usage, nor is it live CPU/RAM consumption. To observe runtime resource usage, use tools like `docker stats` or a dedicated monitoring system.

### Choosing columns with `--format`

The Docker CLI uses **Go templates** for formatting:

```bash
docker ps -a --format 'table {{.Names}}\t{{.Image}}\t{{.State}}\t{{.Status}}'

docker ps --format 'table {{.ID}}\t{{.Names}}\t{{.Ports}}'
```

Useful placeholders: `{{.ID}}`, `{{.Names}}`, `{{.Image}}`, `{{.Command}}`, `{{.CreatedAt}}`, `{{.RunningFor}}`, `{{.State}}`, `{{.Status}}`, `{{.Ports}}`, `{{.Labels}}`, `{{.Networks}}`, `{{.Mounts}}`.

To extract a specific label:

```bash
docker ps -a --format 'table {{.Names}}\t{{.Label "env"}}\t{{.Status}}'
```

For programmatic processing, you can emit one JSON object per line:

```bash
docker ps -a --format '{{json .}}'
```

Each line is a JSON object representing **one container**, not a single JSON array by default. If a script monitors multiple environments, avoid parsing columns by fixed whitespace because name, image, port, and status lengths vary. Prefer `--format` or the Docker Engine API.

## 9. When to Use `docker ps`, `docker inspect`, `docker logs`, and `docker stats`

`docker ps` is a **table of contents** for quickly locating containers; it is not the source of detailed data for every issue.

| Need | Suitable command | Why |
| --- | --- | --- |
| List active containers | `docker ps` | Shows ID, name, image, status, ports |
| Find exited containers | `docker ps -a --filter 'status=exited'` | Default `docker ps` omits exited containers |
| Confirm exact ID, labels, and config | `docker inspect CONTAINER` | Returns detailed configuration and state data |
| See what the app logged before exiting | `docker logs CONTAINER` | Retrieves container stdout/stderr if supported by driver and configuration |
| View live CPU, RAM, network, and I/O | `docker stats` | Observes runtime resource usage |
| Inspect port mappings | `docker port CONTAINER` | Returns published port information for the container |
| View running processes | `docker top CONTAINER` | Inspects processes inside the container |

Example diagnosing `pslab-fail`:

```bash
docker ps -a --filter 'name=pslab-fail'
docker logs pslab-fail
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' pslab-fail
```

The expected output is `exited 7` (status and exit code). `docker logs` reveals the `failed` string written to stderr by the program. Other cases may produce no logs; investigate further using exit code, error field, restart count, events, and runtime environment.

## 10. `docker ps` in a Docker Compose Environment

Compose creates and manages containers belonging to a **project/service**. Names generated by Compose typically combine project name, service name, and replica index, such as `shop-api-1`; however, `container_name` settings, Compose versions, or naming conventions can produce different results. Therefore, monitoring tools should not rely rigidly on a single name pattern.

```bash
# Inside a project directory containing compose.yaml:
docker compose ps
docker compose ps --all

# Inspect all containers in the Docker daemon:
docker ps -a

# Query by Compose-managed labels; adjust shop, api as appropriate:
docker ps -a --filter 'label=com.docker.compose.project=shop'
docker ps -a --filter 'label=com.docker.compose.service=api'
```

`docker compose ps` focuses on the containers of the **Compose project**; `docker ps` views the entire current Docker daemon/context. Compose also attaches labels such as `com.docker.compose.project` and `com.docker.compose.service` for more stable querying by deployment intent.

Running `docker compose up --force-recreate` or an update process may delete and recreate containers. The name looks identical to before, yet the **container ID changes**; monitoring systems should associate IDs with deployment timestamps/sessions rather than treating an ID as an immutable service identifier.

## 11. Common Mistakes and Misconceptions

| Symptom | Possible cause | Verification and resolution |
| --- | --- | --- |
| Container missing from `docker ps` | Container has `exited` or never started | Try `docker ps -a`, read `STATUS` |
| `docker run --name ...` reports conflict | Name already belongs to a container, even if stopped | `docker ps -a --filter 'name=...'`; intentionally reuse, rename, or remove the old object |
| `docker ps` differs across two machines | Different Docker context, daemon, user permissions, or host | `docker context show`, `docker info`; verify target daemon |
| `name=api` returns too many rows | Name filter matches substrings | Use an exact-match pattern and review results |
| Container with exit code 7 not found | Ran `docker ps` without `-a`, or filtered wrong field | `docker ps -a --filter 'exited=7'` |
| Two rows with same IMAGE but different IDs | Two separate containers from one image | Rely on `CONTAINER ID` and `NAMES` |
| Container `Up` but API does not respond | Process is alive, but app, health, or network has an issue | `docker logs`, `docker port`, `docker inspect`, HTTP health check |
| Updated image tag, yet container looks unchanged | Container is still the object created from the old image | Check image ID/digest in `docker inspect`; redeploy in a controlled way |
| Script acts on wrong container | Overly broad name filter or failed to check output | Use standardized labels, multi-filter queries, and preview results |

### Note on Docker Context and Permissions

`docker ps` lists containers managed by the **daemon that the Docker CLI is currently connected to**. A Docker context can point to a Docker Engine on another machine; Docker Desktop also has configurable backends/contexts. Hence, an empty output does not necessarily mean the whole infrastructure has no containers.

```bash
docker context show
docker context ls
docker info --format '{{.Name}} {{.OSType}}'
```

Access to the Docker Engine/API on many systems grants powerful control over the host. Do not hand out Docker daemon access indiscriminately just to read `docker ps`. Likewise, container names and labels can show up in observability tools; do not store sensitive data in them.

## 12. Safe Workflow When Working with Production Containers

When locating a container before restarting, reading logs, or troubleshooting, proceed in order:

1. **Verify the environment:** check context/daemon, especially when local, staging, and production exist.
2. **List completely:** use `docker ps -a` when unsure whether the container is running or stopped.
3. **Narrow intentionally:** filter by label, name, state, or image. Confirm row count and details before proceeding.
4. **Cross-check the ID:** use `docker inspect` to confirm the current container matches the deployment instance you intend to touch.
5. **Investigate before changing:** review `docker logs`, `docker inspect`, and metrics as needed.
6. **Act only on the verified target:** stop/start/restart/remove are distinct actions; understand their impact on running sessions, data, and connections.

Example filtering specifically for running dev containers in the lab:

```bash
docker ps \
  --filter 'label=training=ps-lab' \
  --filter 'status=running' \
  --format 'table {{.ID}}\t{{.Names}}\t{{.Status}}'
```

To restrict further by environment, add `label=env=dev` alongside `status=running` and inspect the `training` label via `docker inspect`. Avoid automatically deleting every ID returned by a newly tested query.

### Post-lab cleanup

Run the following only if **you created** the five lab containers and no longer need them. `docker rm -f` stops running containers (if any) and **removes the container objects**, including any unsaved writable layer; separately managed volumes are not automatically deleted in the same way.

```bash
docker rm -f \
  pslab-web-dev \
  pslab-web-stage \
  pslab-pending \
  pslab-ok \
  pslab-fail

# Confirm no lab-labeled containers remain:
docker ps -a --filter 'label=training=ps-lab'
```

When running the lab in PowerShell, the `\` line-continuation character used in `bash` snippets is **not PowerShell's line-continuation syntax**. Write each command on a single line, or substitute the line-continuation syntax of your shell.

## 13. Knowledge Self-Check

**Question 1.** A container named `shop-api` stopped in the `exited` state. `docker ps` does not list it. Has the container been deleted? Which command determines this?

**Question 2.** You restart a container. Do its name and ID change? What if you remove it and create a new container with the same name?

**Question 3.** Three containers carry the label `team=payments`; only one is running. How do you list all three? How do you return only the running one?

**Question 4.** Distinguish `docker ps -q` from `docker ps -aq`. Why can missing one character cause incomplete cleanup or reporting?

**Question 5.** A container using `nginx:stable-alpine` shows `Up 10 minutes` yet users report HTTP errors. Which commands do you run next?

**Question 6.** When a Compose application is recreated, why does a monitor that only tracks container IDs lose track of the corresponding service? Which labels help?

**Question 7.** Pick the right command to find all containers that exited with code `7`, and a command to view all container names alongside their statuses in a custom format.

### Suggested Answers

1. Not necessarily deleted; `docker ps` focuses on running containers by default. Use `docker ps -a` and filter `name=shop-api`.
2. Restart preserves ID and name; removing and recreating produces a **new ID**, even if the same name is reused.
3. `docker ps -a --filter 'label=team=payments'`; add `--filter 'status=running'` to show only running ones.
4. `-q` prints IDs; `-aq` includes stopped containers. Missing `-a` omits inactive objects.
5. Inspect `docker logs`, `docker inspect`, `docker port`, health checks, networking, and HTTP endpoints; `Up` does not confirm application health.
6. Containers can be deleted/recreated so their IDs change. Use `com.docker.compose.project` and `com.docker.compose.service` labels to correlate services.
7. `docker ps -a --filter 'exited=7'`; e.g., `docker ps -a --format 'table {{.Names}}\t{{.Status}}'`.

**Key takeaways:** names help humans identify objects; IDs track **a specific container instance**; labels help manage **groups of containers**; `docker ps` provides quick listings, while `docker inspect` and other inspection commands verify deeper details. Always start by confirming the right Docker daemon/context and using `-a` when investigating stopped containers.
