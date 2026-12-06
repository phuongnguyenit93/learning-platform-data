# Reading Metadata and Filtering Fields with `docker inspect --format`

When a container fails on startup, is unreachable on its published port, or cannot write to a volume, the first thing to verify is **the exact configuration Docker Engine is running that container with**. `docker inspect` returns metadata for Docker objects, and `docker inspect --format` extracts specific fields or formats output using **Go templates**. This lets you inspect process status, exit codes, networking, mounts, images, users, resource limits, and many other properties without manually hunting through a huge JSON blob.

This lesson belongs to the **Inspection and Logs** section of Docker. Reading metadata ties directly into Docker Engine, images/containers, networks, volumes, Dockerfiles, BuildKit, Compose, and application operations and security. In practice, pairing `docker inspect` with `docker logs` and resource metrics speeds up root-cause analysis with concrete evidence.

After this lesson, you will be able to:

- Distinguish current Docker Engine metadata from logs emitted by the application.
- Read the JSON structure from `docker inspect` and select fields using `--format`/`-f`.
- Use Go template constructs such as `if`, `with`, `range`, `index`, `printf`, and the `json` function.
- Query state, exit codes, health checks, images, labels, ports, networks, mounts, and runtime configurations.
- Distinguish container inspect schemas from image, volume, and network schemas, avoiding querying the wrong object type.
- Build a repeatable diagnostic command sequence without inadvertently exposing sensitive data.

## 1. What Problem Does `docker inspect` Solve?

`docker inspect` asks Docker Engine for detailed information about one or more **Docker objects**. By default, the output is formatted as a **JSON array** where each element corresponds to a requested object.

Example:

~~~bash
docker inspect my-container
~~~

An illustrative, abbreviated snippet of container output looks like:

~~~json
[
  {
    "Id": "abc123...",
    "Name": "/my-container",
    "State": {
      "Status": "running",
      "Running": true,
      "ExitCode": 0,
      "OOMKilled": false
    },
    "Config": {
      "Image": "nginx:alpine",
      "User": "",
      "Labels": {}
    },
    "HostConfig": {
      "NetworkMode": "default"
    },
    "NetworkSettings": {},
    "Mounts": []
  }
]
~~~

The values above **merely illustrate structure**; IDs, network modes, timestamps, and other fields vary by Engine version and container creation options. Do not use this truncated JSON as input to create Docker objects.

| Tool | Question It Answers Best |
| --- | --- |
| `docker ps`, `docker ps -a` | Which containers exist, and are they running or stopped? |
| `docker inspect` | What exact configuration and state does Engine store for an object? |
| `docker inspect --format` | Which specific metadata field do I need to inspect or consume in a script? |
| `docker logs` | What did the main process write to STDOUT/STDERR that the logging driver captured? |
| `docker stats` | How much CPU, RAM, and I/O is the container using right now? |
| `docker events` | Which lifecycle events are happening or were recently recorded by Engine? |

**Scope note:** inspect is a snapshot of metadata **at the time the command runs**. It is neither a historical log stream, a long-term metrics monitor, nor proof that the application handles requests properly. For example, `running` only confirms the main process is alive; HTTP endpoints can still fail.

## 2. Preparing a Sample Container with Rich Metadata

This lab uses an Nginx image to create a container with a name, label, published port, and named volume. The commands below work in Bash/zsh on Linux/macOS or PowerShell with Docker Desktop; enter commands on **a single line** to avoid line-continuation differences across shells.

Verify Engine connectivity:

~~~bash
docker version
docker info
docker pull nginx:alpine
~~~

If `docker version` shows only Client without Server, check your daemon, Docker Desktop, and context first. Create the container:

~~~bash
docker run -d --name inspect-demo --label org.example.component=web -p 127.0.0.1:8086:80 --mount type=volume,src=inspect-lesson-data,dst=/var/cache/nginx nginx:alpine
~~~

Notable components:

- `-d` runs Nginx in the background; the container stays `running` while its main process remains active.
- `--name inspect-demo` sets a fixed name for querying.
- `--label org.example.component=web` attaches key/value metadata.
- `-p 127.0.0.1:8086:80` publishes container port 80 to host loopback port 8086.
- `--mount type=volume,src=inspect-lesson-data,dst=/var/cache/nginx` creates/uses a Docker named volume and mounts it to Nginx's cache directory.

Observe:

~~~bash
docker ps --filter name=inspect-demo
docker logs --tail 20 inspect-demo
docker inspect inspect-demo
~~~

If the name `inspect-demo` or port `8086` is already in use, inspect existing resources before changing the name/port. Adjust subsequent commands accordingly if changed, and never remove containers serving important data.

## 3. `--format` Syntax and Field Paths

Basic syntax:

~~~text
docker inspect [--type TYPE] [--format TEMPLATE] OBJECT [OBJECT...]
docker inspect -f TEMPLATE OBJECT
~~~

Examples retrieving ID, status, and name:

~~~bash
docker inspect --format '{{.Id}}' inspect-demo
docker inspect --format '{{.Name}}' inspect-demo
docker inspect --format '{{.State.Status}}' inspect-demo
~~~

`{{...}}` delimits **Go template** expressions. The leading dot (`.`) represents the current metadata object; `.State.Status` accesses the `Status` field inside `State`. Note the exact syntax `{{.State.Status}}`, without arbitrary spaces inside field names.

`--format` and `-f` are aliases of the same option:

~~~bash
docker inspect -f '{{.State.Status}}' inspect-demo
docker inspect --format '{{.State.Status}}' inspect-demo
~~~

Expected output while Nginx is running:

~~~text
running
~~~

### 3.1. Why Use Single Quotes?

In these examples, single quotes `'...'` wrap the entire template so Bash/zsh or PowerShell does not expand special characters inside. Templates often contain double quotes, spaces, braces, and `$` for template variables.

Example executed directly in **PowerShell** or **Bash/zsh**:

~~~bash
docker inspect --format '{{index .Config.Labels "org.example.component"}}' inspect-demo
~~~

In Windows **cmd.exe**, quoting rules differ from PowerShell: single quotes do not prevent expansion the same way, and templates containing double quotes may require cmd-specific escaping. To follow the examples cleanly, use PowerShell, Windows Terminal with PowerShell, or Bash/WSL. When passing templates in CI, verify which shell executes the step before choosing escaping rules.

### 3.2. Raw JSON vs. Formatted Template Output

~~~bash
docker inspect inspect-demo
docker inspect --format '{{json .}}' inspect-demo
docker inspect --format '{{.State.Status}}' inspect-demo
~~~

The first command returns a **JSON array** containing one element. The second uses Docker's `json` formatter function to emit a **JSON object** for each item; when querying multiple objects, each object renders per the template. The third prints a single short value. If downstream tools expect a standard JSON array or complex parsing, pick an appropriate output format rather than assuming multiple `{{json .}}` lines form a single JSON array.

## 4. Reading Container State and Lifecycle Timestamps

State metadata is grouped under `State`:

~~~bash
docker inspect -f '{{.State.Status}}' inspect-demo
docker inspect -f '{{.State.Running}}' inspect-demo
docker inspect -f '{{.State.Pid}}' inspect-demo
docker inspect -f '{{.State.StartedAt}}' inspect-demo
docker inspect -f '{{.State.FinishedAt}}' inspect-demo
docker inspect -f '{{.State.ExitCode}}' inspect-demo
docker inspect -f '{{.State.OOMKilled}}' inspect-demo
~~~

| Field | Diagnostic Meaning | Misleading Inference to Avoid |
| --- | --- | --- |
| `State.Status` | State such as `created`, `running`, `exited`, `restarting` | `running` does not guarantee the app is ready |
| `State.Running` | Boolean indicating whether the main process is running | Does not prove HTTP requests succeed |
| `State.Pid` | PID of the main process on the Engine host | On Docker Desktop this is a Linux-backend PID, not a Windows/macOS host PID |
| `State.StartedAt` | When the process started | Not when the image was built |
| `State.FinishedAt` | Most recent termination timestamp, if any | Running containers can show a zero-time value here |
| `State.ExitCode` | Exit code from the last main-process exit | Do not treat `0` as success while the container is still running |
| `State.OOMKilled` | Whether Engine recorded an OOM kill for the container | Exit code `137` does not by itself prove OOM |

You can print multiple values on one line:

~~~bash
docker inspect --format 'name={{.Name}} state={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' inspect-demo
~~~

Example output:

~~~text
name=/inspect-demo state=running exit=0 oom=false
~~~

### 4.1. Checking Exit Code After Stopping

~~~bash
docker stop inspect-demo
docker inspect -f '{{.State.Status}} {{.State.ExitCode}} {{.State.FinishedAt}}' inspect-demo
docker logs --tail 30 inspect-demo
~~~

Now `State.Status` is typically `exited`. The Nginx image handles stop signals; resulting exit codes depend on how the process exited and which signal it received. When diagnosing, read **both** exit code, `OOMKilled`, logs, and deployment history. Never assume a non-zero exit code automatically means an application code bug.

Start it again to continue the remaining sections:

~~~bash
docker start inspect-demo
docker inspect -f '{{.State.Status}}' inspect-demo
~~~

### 4.2. Health Checks May Be Absent

Not every image or container defines a `HEALTHCHECK`. Accessing `{{.State.Health.Status}}` directly when `State.Health` does not exist can cause a formatter error. A safer pattern:

~~~bash
docker inspect --format '{{with .State.Health}}{{.Status}}{{else}}no healthcheck{{end}}' inspect-demo
~~~

If a health check is configured, `Status` returns `starting`, `healthy`, or `unhealthy`; if absent, the template prints `no healthcheck`. You can also inspect the whole sub-object:

~~~bash
docker inspect --format '{{json .State.Health}}' inspect-demo
~~~

For containers without a health check, the JSON value may be `null`. A health check reflects only the test declared in the image/container; it never replaces real API requests or dependency checks.

## 5. Reading Image, Process, and Runtime Configuration

Container inspect objects generally contain these major sections:

| Section / Field | Contains |
| --- | --- |
| `Config` | Image config applied/overridden for the container: image reference, env, command, entrypoint, user, labels |
| `HostConfig` | Host-related runtime settings: networking, mounts, ports, memory, CPU, restart policy, logging |
| `State` | Process status and exit results |
| `NetworkSettings` | Active network attachments, IP addresses, and port mappings |
| `Mounts` | Mounts actually attached to the container |
| `Image` | Image ID used to create the container |

Query specific configuration fields:

~~~bash
docker inspect -f '{{.Config.Image}}' inspect-demo
docker inspect -f '{{.Image}}' inspect-demo
docker inspect -f '{{.Config.User}}' inspect-demo
docker inspect -f '{{json .Config.Entrypoint}}' inspect-demo
docker inspect -f '{{json .Config.Cmd}}' inspect-demo
docker inspect -f '{{json .HostConfig.RestartPolicy}}' inspect-demo
docker inspect -f '{{.HostConfig.Memory}}' inspect-demo
docker inspect -f '{{.HostConfig.NanoCpus}}' inspect-demo
~~~

**Distinguishing image reference vs. image ID:** `Config.Image` typically stores the name/tag used at creation (e.g., `nginx:alpine`); `Image` stores the internal image ID/digest referenced by the container. A tag can later be repointed to a newer image, while already-created containers do not automatically switch images just because the tag changed.

`Config.User` may be an empty string when no user is explicitly set in the image or container config; on many Linux images this defaults to root, though an entrypoint script may drop privileges itself. To verify the running process's identity, pair with `docker exec inspect-demo id` if the image has `id`. Minimal images may lack a shell or that utility.

`HostConfig.Memory` typically shows the memory limit in **bytes**; `0` usually means no explicit memory limit was set via that field. `NanoCpus` represents CPU limits in nano-CPUs when applied; for other CPU controls (quota, period, cpuset), read the respective fields. Never judge all resource constraints from a single field alone.

### 5.1. Labels: Keys Containing Dots Must Use `index`

The label attached via `--label org.example.component=web` lives inside the `Config.Labels` map. Inspect all labels:

~~~bash
docker inspect --format '{{json .Config.Labels}}' inspect-demo
~~~

Retrieve just the desired label:

~~~bash
docker inspect --format '{{index .Config.Labels "org.example.component"}}' inspect-demo
~~~

Output:

~~~text
web
~~~

Do not write `{{.Config.Labels.org.example.component}}`: dots inside a **key name** would be parsed as nested field traversal. The `index MAP "KEY"` template function looks up a map entry by its **literal key string**. This rule also matters for network names, port keys containing `/`, and labels containing hyphens.

**Security:** `Config.Env`, commands, mount paths, and occasionally labels can hold secrets. For instance, `docker inspect --format '{{json .Config.Env}}'` can expose tokens passed via environment variables. Query only needed fields, restrict access to Docker Engine, and never paste raw inspect JSON into public tickets or chats.

## 6. Reading Networks and Published Ports with `map`/`index`/`range`

A container can join one or more Docker networks. `NetworkSettings.Networks` is a **map** keyed by network name. Inspect the whole map as JSON:

~~~bash
docker inspect --format '{{json .NetworkSettings.Networks}}' inspect-demo
~~~

With default `docker run`, containers commonly attach to the `bridge` network. Under Compose, network names typically derive from the project name; avoid hard-coding `bridge` across all environments.

### 6.1. Extracting Each Network's IP Address

Go templates provide `range`, which iterates over both keys and values:

~~~bash
docker inspect --format '{{range $name, $net := .NetworkSettings.Networks}}{{printf "%s = %s\n" $name $net.IPAddress}}{{end}}' inspect-demo
~~~

Illustrative output:

~~~text
bridge = 172.17.0.2
~~~

Actual IPs vary by network and timing, and may differ or be empty when disconnected. This is an IP **inside the Docker network**, which Windows/macOS hosts cannot always reach directly. On Docker Desktop, test host → container traffic through **published ports**.

To inspect only a network named `bridge`:

~~~bash
docker inspect --format '{{with index .NetworkSettings.Networks "bridge"}}{{.IPAddress}}{{else}}not attached to bridge{{end}}' inspect-demo
~~~

`with` rebinds `.` to the looked-up value if present; `else` prints a fallback message when no matching entry exists. In Compose or custom networks, replace `bridge` with the actual network name or use `range` to avoid hard-coding names.

### 6.2. Extracting Port Bindings with `/` in the Key

Run:

~~~bash
docker inspect --format '{{json .NetworkSettings.Ports}}' inspect-demo
docker inspect --format '{{json (index .NetworkSettings.Ports "80/tcp")}}' inspect-demo
docker inspect --format '{{json .HostConfig.PortBindings}}' inspect-demo
~~~

Illustrative output for `80/tcp`:

~~~json
[
  {
    "HostIp": "127.0.0.1",
    "HostPort": "8086"
  }
]
~~~

`NetworkSettings.Ports` shows effective port mappings; `HostConfig.PortBindings` shows the requested publish configuration. The `80/tcp` key requires `index` because it contains `/`. `Config.ExposedPorts` only lists ports declared as exposed by the container/image; **`EXPOSE` does not publish ports to the host**.

You can compare:

~~~bash
docker inspect --format '{{json .Config.ExposedPorts}}' inspect-demo
docker inspect --format '{{json .NetworkSettings.Ports}}' inspect-demo
~~~

If requests to `http://127.0.0.1:8086` fail, first verify `HostIp`, `HostPort`, `running` status, and application logs. Inspect fields reflect bindings recorded by Engine; they do not guarantee firewalls, proxies, in-container listeners, or end-to-end networking are working.

## 7. Reading Mounts: Bind Mount or Named Volume?

`Mounts` is an **array** of mount entries applied to the container. View as JSON:

~~~bash
docker inspect --format '{{json .Mounts}}' inspect-demo
~~~

Key attributes:

| Attribute | Identifies |
| --- | --- |
| `Type` | `volume`, `bind`, or another mount type |
| `Name` | Named volume name, if applicable |
| `Source` | Source path on the host/Linux backend or mountpoint |
| `Destination` | Target path inside the container filesystem |
| `RW` | `true` if mounted read-write, `false` if read-only |
| `Propagation` | Mount propagation mode where applicable |

Format concise lines with `range` and `printf`:

~~~bash
docker inspect --format '{{range .Mounts}}{{printf "type=%s name=%s dest=%s rw=%t\n" .Type .Name .Destination .RW}}{{else}}no mounts{{end}}' inspect-demo
~~~

For the Nginx example, there will be a named volume entry with `Name` `inspect-lesson-data`, `Destination` `/var/cache/nginx`, `Type` `volume`, and `RW` `true`. Some images include extra mounts from the runtime or config, so always verify actual output.

**Distinction:** `RW=true` only means the mount is configured read-write; processes can still receive `Permission denied` due to UID/GID, ACLs, user namespaces, or security modules. For bind mounts on Docker Desktop, `Source` may be a Linux path inside the backend VM—do not assume it is directly openable in PowerShell or Finder.

## 8. Advanced Templates: `if`, `with`, `range`, `printf`, `json`, and `len`

Go templates in Docker are a **data-formatting language**, not a shell script or JavaScript. These constructs help extract metadata cleanly:

| Construct | Effect | Example |
| --- | --- | --- |
| `{{.Field}}` | Access a field | `{{.State.Status}}` |
| `{{index .Map "key"}}` | Look up a map entry by literal key | `{{index .Config.Labels "org.example.component"}}` |
| `{{if .State.Running}}...{{else}}...{{end}}` | Conditional branch | Categorize state |
| `{{with .State.Health}}...{{else}}...{{end}}` | Scope to object if non-empty | Avoid error when healthcheck is absent |
| `{{range .Mounts}}...{{else}}...{{end}}` | Iterate array/map with empty fallback | Print each mount |
| `{{printf "%s" .Name}}` | Format strings or numbers | Build a single report line |
| `{{json .Mounts}}` | Serialize value as JSON | Pipe to structured tools |
| `{{len .Mounts}}` | Count array/map items | Count mounts |

Compact one-line summary for a container:

~~~bash
docker inspect --format 'name={{.Name}} state={{.State.Status}} mounts={{len .Mounts}} image={{.Config.Image}}' inspect-demo
~~~

Conditional status classification:

~~~bash
docker inspect --format '{{if .State.Running}}RUNNING{{else}}NOT RUNNING{{end}}' inspect-demo
~~~

Handling optional fields:

~~~bash
docker inspect --format '{{with .State.Health}}health={{.Status}}{{else}}health=not-configured{{end}}' inspect-demo
~~~

Iterating mounts, one per line:

~~~bash
docker inspect --format '{{range .Mounts}}{{println .Type .Destination}}{{end}}' inspect-demo
~~~

Additional helper functions like `lower`, `upper`, and `join` exist in Docker CLI's formatter; verify exact availability for your Docker version. You cannot invoke arbitrary OS commands from a template; for complex logic, extract JSON and parse it with standard CI tools.

### 8.1. Querying Multiple Containers

`docker inspect` accepts multiple names or IDs:

~~~bash
docker inspect --format '{{.Name}} {{.State.Status}}' inspect-demo
~~~

If you also manage another container named `other-demo`, pass both:

~~~text
docker inspect --format '{{.Name}} {{.State.Status}}' inspect-demo other-demo
~~~

The template evaluates **once per object**, usually producing one line per object when the template adds no extra newlines. Do not try to string-concatenate objects into fake JSON arrays. In scripts, treat each output as a record and include `Id` or `Name` to distinguish lines. Every passed name/ID must exist, or Docker returns a lookup error.

### 8.2. `--format` Does Not Determine Success by Itself

`--format` changes only **how metadata is displayed**; it does not turn inspection into a health check. For instance, `docker inspect -f '{{.State.ExitCode}}'` can print `0` while a container is still running and has not exited yet, so pair it with `State.Status`. Likewise, `State.OOMKilled=false` does not prove no memory errors occurred anywhere in the system.

The command can fail if the template has syntax errors, a field is missing, an object does not exist, or Docker Engine is unreachable. In CI scripts, check **the exit code of `docker inspect`** and log errors alongside field values instead of checking only for non-empty stdout.

## 9. Not Every Object Shares the Same Schema

Docker manages images, containers, networks, and volumes; each object type has a distinct metadata structure. For example, `State.Status` applies to containers, not images, volumes, or networks.

| Object | Type-Specific Command | Fields to Inspect |
| --- | --- | --- |
| Container | `docker container inspect inspect-demo` | `State`, `Config`, `HostConfig`, `NetworkSettings`, `Mounts` |
| Image | `docker image inspect nginx:alpine` | `Id`, `RepoTags`, `RepoDigests`, `Architecture`, `Config`, `RootFS` |
| Volume | `docker volume inspect inspect-lesson-data` | `Name`, `Driver`, `Mountpoint`, `Scope` |
| Network | `docker network inspect bridge` | `Name`, `Driver`, `IPAM`, `Containers` |

Query examples by type:

~~~bash
docker image inspect --format '{{.Id}}' nginx:alpine
docker image inspect --format '{{json .RepoDigests}}' nginx:alpine
docker volume inspect --format '{{.Name}} {{.Driver}} {{.Mountpoint}}' inspect-lesson-data
docker network inspect --format '{{.Name}} {{.Driver}}' bridge
~~~

`docker image inspect` reports platform metadata via `{{.Architecture}}`; for multi-architecture images, output reflects the pulled or platform-selected image variant. On Docker Desktop, a volume's `Mountpoint` lies inside the Linux backend, not a folder directly editable on Windows/macOS. Use the Docker CLI and appropriate backup tools to handle volume data.

To avoid name collisions across object types, use the **type-specific inspect subcommand**, or pass `--type=container` to the generic command:

~~~bash
docker inspect --type=container --format '{{.State.Status}}' inspect-demo
~~~

Do not run a container template against an image or volume and mistake a missing-field error for corrupted image metadata. Always confirm the **object type** first.

## 10. Using `inspect` to Diagnose Incidents

Suppose an application is unreachable at `localhost:8086`. Move systematically from **state** to **runtime config**, then to **logs/metrics**:

~~~mermaid
flowchart TD
    A["Application unreachable"] --> B["docker ps -a"]
    B --> C{"Container still running?"}
    C -->|No| D["inspect State + ExitCode + OOMKilled"]
    D --> E["logs for startup errors / signals"]
    C -->|Yes| F["inspect Ports + Networks"]
    F --> G{"Ports published properly?"}
    G -->|No| H["Fix -p / ports, recreate container"]
    G -->|Yes| I["Check app listener, firewall, proxy"]
    E --> J["Identify root cause and re-test"]
    I --> J
~~~

Example sequence reading only relevant fields:

~~~bash
docker ps -a --filter name=inspect-demo
docker inspect -f '{{.State.Status}} {{.State.ExitCode}} {{.State.OOMKilled}}' inspect-demo
docker inspect -f '{{json .NetworkSettings.Ports}}' inspect-demo
docker inspect -f '{{json .Mounts}}' inspect-demo
docker inspect -f '{{json .HostConfig.RestartPolicy}}' inspect-demo
docker logs --timestamps --tail 50 inspect-demo
docker stats --no-stream inspect-demo
~~~

`docker stats` reports live resource usage while the container runs; for stopped containers, you cannot deduce prior activity from a single snapshot. `docker logs` reads stdout/stderr retained by the logging mechanism, but does not replace network, volume, or health checks.

| Symptom | Helpful Inspect Fields | Next Check |
| --- | --- | --- |
| Container started then exited | `State.Status`, `State.ExitCode`, `State.FinishedAt` | `docker logs`, command/entrypoint, dependencies, signals |
| Exit code 137 | `State.OOMKilled`, `HostConfig.Memory` | Memory metrics, host logs, stop/kill events |
| Running yet HTTP times out | `NetworkSettings.Ports`, `NetworkSettings.Networks` | App listening address/port, DNS, firewall, route |
| App cannot read/write files | `Mounts`, `Config.User` | Actual UID/GID, permissions, mount paths |
| Repeated restarts | `RestartCount`, `HostConfig.RestartPolicy`, `State` | Logs, dependencies, health checks, restart config |
| Expected new image yet app acts old | `Config.Image`, `Image` | Compare running image ID with registry's newer image |
| Health status missing | `State.Health` may be absent | Inspect `Config.Healthcheck`, readiness endpoint |
| Image built for wrong architecture | Image metadata `Architecture`/`Os` | Host platform, manifests, multi-arch build config |

### 10.1. Limits of a Single `inspect` Call

Metadata can change rapidly as containers restart, attach to networks, or get deleted. Calling `inspect` twice in a row does not produce an atomic snapshot of the entire system. For transient issues, record timestamps alongside inspect results, events, and logs, and rely on metrics/observability platforms for historical analysis.

In particular, never infer causality blindly from `inspect`: `OOMKilled=false` does not prove a child process avoided memory pressure, `Mounts.RW=true` does not guarantee filesystem permissions for the app's UID, and `running` does not mean `healthy`.

## 11. Security and Using `inspect` in CI/CD

Access to Docker Engine is powerful: anyone permitted to inspect containers can see environment settings, mount paths, labels, and related metadata. In shared environments:

1. Grant Docker daemon access by role; never expose an unencrypted Docker API to the internet just to read metadata.
2. Never print full `Config.Env` or raw inspect JSON in CI logs if it may expose passwords, tokens, or sensitive paths.
3. When attaching diagnostic output to tickets, extract only required fields such as `State.Status`, `ExitCode`, port mappings, and sanitized mounts.
4. Distinguish **desired** config in Compose/Dockerfiles from **running** config reported by inspect. If they differ, check whether the container was recreated after config edits.
5. For deployed artifacts, record the actual image ID/digest of the running container so you can verify it against tested builds and support rollbacks.

In pipelines, use `docker inspect -f` only when you know the object exists and its schema matches. When filtering many objects, aggregating, or doing quantitative comparisons, extracting JSON and processing it with standard CI tools is clearer than an overly long Go template. Short templates work great for quick manual checks; structured JSON keeps automated tooling testable and maintainable.

## 12. Integrated Lab Exercises

### Exercise A: Reading `State`, `Config`, and Labels

1. Create `inspect-demo` with Nginx as in Section 2; verify `docker ps` shows it running.
2. Use `docker inspect -f` to extract `Name`, `State.Status`, `Config.Image`, and `Image`.
3. Extract only the `org.example.component` label using `index`; explain why regular dot notation fails.
4. Stop the container, inspect `State.Status`, `State.ExitCode`, and `State.FinishedAt`, then start it again.

### Exercise B: Filtering Networks, Ports, and Volumes

1. Print `NetworkSettings.Networks` with `json`, then use `range` to list each network's name and IP.
2. Extract `80/tcp` using `index .NetworkSettings.Ports`; verify `HostIp` and `HostPort` match your `-p` flag.
3. Iterate `Mounts` with `range` to print `Type`, `Name`, `Destination`, and `RW`; confirm the named volume `inspect-lesson-data`.
4. Use `docker volume inspect` to read `Driver` and `Mountpoint`, and explain why a Docker Desktop backend path is not directly a host directory.

### Exercise C: Simulating a Diagnostic Case

1. Act as an operator receiving an alert that "the service is unresponsive." Record outputs of `docker ps -a`, `State`, `NetworkSettings.Ports`, and `docker logs`.
2. Suppose the container exited: use `ExitCode` and `OOMKilled` to form a **hypothesis**, and state what extra evidence you need before concluding root cause.
3. Suppose the container is still running: compare host/container ports against the app's listening address, then check networking/firewalls.
4. Write a **single-line** template printing the container's name, status, image, and mount count.

Once done practicing, stop and remove only the lesson container:

~~~bash
docker stop inspect-demo
docker rm inspect-demo
~~~

Named volumes **are not automatically deleted** by those two commands. If `inspect-lesson-data` was created solely for this exercise and you are sure no data is needed:

~~~bash
docker volume rm inspect-lesson-data
~~~

Do not run broad cleanup commands like `docker system prune --volumes` merely to wrap up a lesson, as they can destroy data outside this lab's scope.

**Completion criteria:** you can locate metadata for the exact object, use `--format` to extract nested fields or map keys, read states/ports/mounts, handle optional fields safely, and combine results with logs to reason about root causes. This forms the foundation for observable, resource-controlled, and verifiable container operations.

### References

- [Docker CLI: docker inspect](https://docs.docker.com/reference/cli/docker/inspect/)
- [Docker CLI: formatting output](https://docs.docker.com/engine/cli/formatting/)
- [Docker CLI: docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/)
- [Docker CLI: docker image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/)
- [Docker CLI: docker volume inspect](https://docs.docker.com/reference/cli/docker/volume/inspect/)
- [Docker CLI: docker network inspect](https://docs.docker.com/reference/cli/docker/network/inspect/)
- [Docker CLI: docker container logs](https://docs.docker.com/reference/cli/docker/container/logs/)
