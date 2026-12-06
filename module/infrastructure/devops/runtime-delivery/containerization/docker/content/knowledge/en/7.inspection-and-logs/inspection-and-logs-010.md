# Tracking Object Lifecycles with `docker events`

## 1. Objectives and Context

When operating a containerized application, the question is often not just **whether a container is running or stopped**, but **what happened beforehand**: when was the container created, who requested a stop, was it killed due to memory exhaustion, was an image just pulled, or was a volume recently created or deleted? `docker ps` and `docker inspect` mainly show state at inspection time; `docker logs` shows program output; and **`docker events` lets you observe lifecycle changes of Docker Engine objects**.

This lesson belongs to the **Inspection and Logs** chapter of the **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER** module. Understanding events supports observing Docker Engine, images, containers, networks, and volumes, connects with Dockerfile, BuildKit, and Compose workflows, and aids deployment/runtime troubleshooting, resource control, and supply-chain security.

After this lesson, learners will be able to:

- Explain what a **Docker event** is and distinguish events from current state, application logs, metrics, and audit logs.
- Stream live events using `docker events`, filtering by object type, action, name/ID, or labels.
- Read basic event fields: `Type`, `Action`, `Actor.ID`, `Actor.Attributes`, timestamps, and Engine scope.
- Use `--since`, `--until`, and `--format` to query recent events and emit structured output.
- Interpret event sequences to isolate container crashes/restarts, healthchecks, network operations, volume actions, and image updates.
- Understand event stream limitations and design suitable collection/retention workflows for long-term investigations.

## 2. Where Do Docker Events Come From?

**`docker events`** is a CLI command calling the **Docker Engine API** to subscribe to events emitted by the **Docker daemon (`dockerd`)**. The daemon emits events whenever managed objects change state or undergo tracked operations.

```mermaid
flowchart LR
    U["Operator / CI"] --> CLI["Docker CLI: docker events"]
    CLI -->|"Connects to Engine API"| D["Docker daemon"]
    D -->|"Event stream"| CLI
    D --> C["Container lifecycle"]
    D --> I["Image operations"]
    D --> N["Network operations"]
    D --> V["Volume operations"]
    CLI --> O["Terminal / event collector"]
    O --> A["Search, correlation, alerting"]
```

As shown, the event source is the **target Engine**, not necessarily the machine where your terminal runs. If your CLI targets a remote Docker context, `docker events` streams events from that remote daemon. Each Engine has its own event scope; watching one Engine never gives a cluster-wide view across every machine.

Verify where your CLI is connected:

```bash
docker context show
docker context ls
docker version
```

`docker version` displays Server info only when the daemon connection succeeds. If that command fails due to socket permissions or endpoint issues, `docker events` cannot receive events from that Engine either.

### 2.1 How Do Events, Logs, Inspect, and Stats Differ?

| Information Source | Question Answered | Examples | Limitations |
| --- | --- | --- | --- |
| **`docker events`** | *What lifecycle changes or operations occurred?* | `create`, `start`, `die`, `destroy`, `oom`, `health_status: unhealthy` | Does not retain full history forever; lacks full application context |
| **`docker logs`** | *What did the app process write to logs captured by Docker?* | Stack traces, DB connection errors | Depends on logging driver and how the app logs |
| **`docker inspect`** | *What metadata and state does the object currently have?* | `State.ExitCode`, `State.OOMKilled`, mounts, networks | Point-in-time snapshot; deleted objects can no longer be inspected |
| **`docker ps -a`** | *Which containers are running, exited, or present?* | Container list and status | Does not reconstruct prior state transitions |
| **`docker stats`** | *What resources are containers consuming?* | CPU, memory, network I/O, PIDs | Live/snapshot counters, not historical metric series |
| **Metrics/traces/audit systems** | *Impact severity, timing, request traces, or operator accountability?* | Error rates, latency, trace IDs, audit actors | Must be configured and collected separately |

For instance, a `die` event confirms a container terminated; `docker inspect` gives the exit code; `docker logs` may reveal a stack trace. Seeing `die` alone does not prove whether the container hit OOM, failed authentication, or exited cleanly.

## 3. Structure of a Docker Engine Event

An event typically carries an **object type**, **action**, **target/acting object ID**, **additional attributes**, and **timestamps**.

Simplified illustrative JSON record (ID and timestamps are synthetic):

```json
{
  "Type": "container",
  "Action": "start",
  "Actor": {
    "ID": "0123456789abcdef",
    "Attributes": {
      "name": "demo-api",
      "image": "nginx:alpine"
    }
  },
  "scope": "local",
  "time": 1790000000,
  "timeNano": 1790000000000000000
}
```

Real payloads may include legacy compatibility fields like `status`/`id` or extra attributes; never treat this simplified record as a rigid schema across all Engine versions.

| Field | Meaning | Usage |
| --- | --- | --- |
| `Type` | Object category, e.g., `container`, `image`, `network`, `volume` | Group related events |
| `Action` | Recorded operation/state change, e.g., `create`, `start`, `die` | Identify state transitions |
| `Actor.ID` | Relevant object ID; meaning varies by event type | Correlate events across steps |
| `Actor.Attributes` | Contextual attributes like `name`, `image`, `exitCode`, labels when present | Add context; not every event shares the same keys |
| `time` | Unix epoch timestamp in **seconds** | Sort and filter by time window |
| `timeNano` | Unix epoch timestamp in **nanoseconds** | Disambiguate closely spaced events at finer resolution |
| `scope` | Event scope, e.g., `local` or another supported scope | Interpret origin, not a substitute for host identity |

Never assume `Actor.Attributes.name` is always present or reflects the object's latest name. Container names can change or be reused; **container ID** is far more reliable for tracking a single container's lifecycle. Across multiple Engines, attach an **Engine ID/endpoint** to avoid collisions.

### 3.1 One Event Does Not Equal Root Cause

An event states that an operation was recorded by the daemon, such as `container die`. It does not explain **why** the application exited. Even a `kill` event requires inspecting the signal, timestamp, and caller/mechanism during root-cause analysis. A high-level command like `docker compose up` can trigger **many events** across images, networks, volumes, and containers.

Timestamps come from the source Engine's system clock. When comparing with application logs from other machines, align timezones, verify clock synchronization (NTP), and distinguish `time` from `timeNano`. Nanosecond precision does not guarantee absolute causal ordering across independent distributed hosts.

## 4. Watching Events in Real Time

### 4.1 Simplest Invocation

```bash
docker events
```

By default, the CLI opens a stream and waits for new events from the Engine. The command **keeps running** until interrupted with `Ctrl+C` or disconnected; seeing no lines immediately simply means no new events have occurred yet, not an error.

Illustrative default output format (IDs and timestamps are examples):

```text
2026-11-30T10:00:00.000000000+07:00 container create 0123456789ab (image=alpine:3.21, name=events-lab-010)
2026-11-30T10:00:00.100000000+07:00 container start 0123456789ab (image=alpine:3.21, name=events-lab-010)
2026-11-30T10:00:04.000000000+07:00 container die 0123456789ab (exitCode=0, image=alpine:3.21, name=events-lab-010)
```

Each line represents **one Engine event**, not an application log record. Depending on the daemon, setup, and actions, you may also see `attach`, `kill`, `stop`, or other actions. Do not treat this sample as a strict guarantee of exact event sets or ordering.

### 4.2 Running an Observer and Action Side by Side

Use **two terminals** connected to the same Docker Engine:

- Terminal A runs `docker events` (optionally filtered by container).
- Terminal B runs `docker run`, `docker stop`, or `docker rm` to trigger state changes.

If the two terminals point to different contexts, containers created on Engine A will never show up on Terminal A watching Engine B. Run `docker context show` in both terminals before starting.

### 4.3 CLI Shows Events Only for the Selected Daemon

In an environment with three separate Docker Engines, running `docker events` on Engine 1 does not aggregate events from Engines 2 and 3. Centralized monitoring requires collectors on each Engine or a multi-source observability platform. Switching a terminal's Docker context later does not redirect an already-open stream; start a new stream instead.

## 5. `--filter`: Narrowing Down to the Right Objects

On a busy Engine, unfiltered `docker events` produces noisy streams. Docker allows repeating `--filter` to select matching events. Common filter keys include `type`, `event`, `container`, `image`, `network`, `volume`, and `label`, depending on object type and Engine version.

### 5.1 View Only Container Events

```bash
docker events --filter 'type=container'
```

On a running Engine, this skips image, network, and volume events. In PowerShell, quoting rules differ from Unix shells, yet the `type=container` filter expression remains identical.

### 5.2 View Events for One Container

```bash
docker events --filter 'type=container' --filter 'container=events-lab-010'
```

When a container has that name, matching events can include `create`, `start`, `die`, and `destroy`. The `container` filter accepts name or ID; prefer ID when tracking one exact container instance, since names can be reused after deletion.

If you connect **after** a container has been deleted or renamed, historical retrieval depends on the time window and the daemon's finite in-memory buffer. Not seeing an event never proves an action never happened.

### 5.3 Filtering by Action

```bash
docker events --filter 'type=container' --filter 'event=die'
```

This monitors only container termination events recorded by the daemon. To watch both `start` and `die`, pass the same filter key multiple times:

```bash
docker events \
  --filter 'type=container' \
  --filter 'event=start' \
  --filter 'event=die'
```

Multiple filters with the **same key** are normally combined with **OR** logic; filters with **different keys** are combined with **AND** logic. Thus `type=container` plus `event=die` matches `die` events **for containers**, not for every object type. Supported filter values vary across object types and versions; test queries whenever results look unexpected.

### 5.4 Filtering by Label

Labels identify containers belonging to a specific project or team:

```bash
docker events --filter 'type=container' --filter 'label=team=payments'
```

This matches only when containers carry that label; Compose also attaches its own project/service labels. Label filtering depends on Engine support and object type and is not present on every event kind. Do not rely on labels alone in place of IDs when distinguishing individual deployments.

Filtering at the source reduces noise on busy hosts, though a filtered stream still does not become durable history or a complete alerting system.

## 6. Choosing Time Windows: `--since` and `--until`

### 6.1 Viewing Recent Events

```bash
docker events --since 10m --filter 'type=container'
```

`--since 10m` requests events starting roughly **10 minutes ago**. After printing buffered events from that window, the stream keeps listening for new events unless an end bound is specified. Press `Ctrl+C` in live sessions once you have enough data.

Docker supports durations like `10m`, RFC 3339 timestamps, and other CLI-supported timestamps/Unix epochs. Use explicit timezone offsets when collaborating across machines to avoid ambiguity.

### 6.2 Bounded Time Windows

```bash
docker events \
  --since 15m \
  --until 1m \
  --filter 'type=container' \
  --filter 'event=die'
```

This queries container `die` events from **15 minutes ago** up to **1 minute ago** relative to command evaluation time. Once the upper bound is reached, the command exits instead of hanging open. This window deliberately **excludes** events from the most recent minute.

For absolute timestamps in pipelines, prefer RFC 3339 with an offset (e.g., `2026-11-30T10:00:00+07:00`), substituting the actual incident timestamps. Never assume an unzoned time string is parsed identically by the CLI, daemon, and human analysts.

### 6.3 Daemon History Buffer Limits

`docker events` **is not a long-term event store**. Docker Engine retains only a bounded number of recent events in memory for historical queries; Docker documentation notes a recent-event buffer limit (commonly cited as 256 events), so `--since` cannot guarantee every historical event in that range remains available. Daemon restarts, disconnects, or heavy event bursts can evict older events.

Accordingly, `--since 24h` does not guarantee 24 hours of complete history. For incident forensics, change auditing, or compliance evidence, **continuously collect and persist events externally** with proper retention.

## 7. Formatting Events for Humans and Programs

### 7.1 Selecting Key Fields

```bash
docker events \
  --filter 'type=container' \
  --format '{{.Time}} {{.Type}} {{.Action}} {{.Actor.ID}}'
```

`--format` accepts Go template expressions supported by the Docker CLI. Here it prints Unix epoch seconds, object type, action, and ID. `.Time` renders as Unix epoch; convert it in downstream tools or stick to default formatting when human-readable timestamps are needed.

Container names and image details typically reside in `.Actor.Attributes`. Never assume every event type defines `name` or `image`, especially for network, volume, or daemon events.

### 7.2 Streaming Line-Delimited JSON

```bash
docker events --format '{{json .}}'
```

This emits one JSON object per event, convenient for ingestion by collectors and parsers. Key names reflect the API/CLI schema version, so parsers should handle missing fields and schema extensions gracefully. Guard JSON streams carefully, as attributes may expose internal names, labels, or operational metadata.

Example streaming container events only:

```bash
docker events --filter 'type=container' --format '{{json .}}'
```

Monitoring agents often ingest JSON lines, enrich them with hostname/Engine ID, parse actions, count restarts/exits, and alert on rapid consecutive `die` events. Remember that **emitting JSON does not add durability**: collectors must run continuously, persist reliably, handle disconnects, and mark data gaps.

## 8. Lifecycles of Docker Object Types

### 8.1 Container

A typical lifecycle when creating, running, and removing a container:

```mermaid
flowchart LR
    C["create"] --> S["start"]
    S --> R["running"]
    R --> D["die"]
    D --> X["destroy"]
    D --> RS["restart per policy, if applicable"]
    RS --> S
```

This is a conceptual flow. Real streams may include additional events such as `attach`, `exec_create`, `exec_start`, `kill`, `stop`, `pause`, `unpause`, `update`, `oom`, and `health_status: healthy/unhealthy` depending on actions and Docker version. Not every termination produces the **exact** same sequence.

| Container Event | Typical Meaning | What Remains Unproven |
| --- | --- | --- |
| `create` | Engine created the container object | Does not prove the application started cleanly |
| `start` | Container began running | Does not prove the service is ready for requests |
| `die` | Main process / container terminated | Does not explain why; check exit code and logs |
| `destroy` | Container object was removed | Does not mean the image or named volumes were removed |
| `kill` | Docker recorded sending a signal to the container | Check which signal and why; does not automatically mean OOM |
| `oom` | Out-of-memory event recorded for the container | Correlate with `State.OOMKilled`, metrics, and kernel logs |
| `health_status: unhealthy` | Healthcheck transitioned to unhealthy | Standalone Docker Engine does not auto-restart solely on unhealthy |
| `pause` / `unpause` | Container paused/resumed | Different from stop/start; processes are frozen per runtime support |
| `rename` / `update` | Name or supported runtime config updated | Does not recreate the image or container |

For hard-to-trace crashes, correlate `create → start → die → start` sequences with `RestartCount` and restart policy. A container restarting after a crash keeps the **same container ID** across restarts, unlike a deployment tool **deleting and recreating a container** with a new ID.

### 8.2 Image

Docker can record image events such as `pull`, `tag`, `untag`, `delete`, and other supported actions.

```bash
docker events --filter 'type=image'
```

Image events reveal what operations the Engine performed on images at a given time. They **do not prove** an image is secure, vulnerability-scanned, or supply-chain compliant. To verify provenance, combine digests, signatures/attestations, SBOMs, and security policies.

### 8.3 Network

Creating networks or connecting containers emits events like `create`, `connect`, `disconnect`, and `destroy`:

```bash
docker events --filter 'type=network'
```

Inspect network names and attributes to track connectivity changes on the target Engine. A `connect` event confirms the Engine attached the endpoint, yet **does not prove** HTTP/TCP traffic between two apps succeeds. Diagnose connectivity failures using `docker network inspect`, DNS, published ports, routing/firewalls, and app logs.

### 8.4 Volume

Volume objects can be created and deleted independently of containers; mount/unmount events depend on the driver and container lifecycle:

```bash
docker events --filter 'type=volume'
```

A volume `destroy` event warrants immediate attention because it can affect stored data. Still, never treat the event stream as a backup system or immutable audit log. When investigating data loss, inspect volume type, driver, operation history, host storage, and backups.

### 8.5 Compose, BuildKit, and Orchestrators

`docker compose` is a client-side plugin sending multiple requests to the Engine. One `docker compose up -d` may pull images, create networks/volumes, and create and start multiple containers; the event stream reflects individual **Engine object operations**, rather than emitting a single overarching "Compose up" event.

`docker build` often uses a separate builder (BuildKit/Buildx); **a daemon's event stream is not guaranteed to capture every build step or build-cache detail**. Observe builds via BuildKit/Buildx output and CI logs.

In Swarm or other orchestrators, orchestrator-level events exist with different semantics and scopes than local container events. Never treat a single node's Docker Engine events as cluster-wide ground truth.

## 9. Lab A: Tracking a Container Lifecycle Across Two Terminals

**Objective:** observe events while creating, running, stopping, and deleting a test container without modifying daemon or app config. Prerequisites: Docker CLI connected to a test Engine and ability to pull `alpine:3.21`. Use `events-lab-010` and verify no collision exists beforehand.

### Step 1 — Verify Context in Both Terminals

```bash
docker context show
docker version
docker ps -a --filter 'name=^/events-lab-010$'
```

If a container with that name already exists, do not delete it right away as it may belong to someone else. Pick a unique lab name and substitute it across all commands below. Both terminals must target the **same Engine**.

### Step 2 — Terminal A: Open the Event Stream First

```bash
docker events \
  --filter 'type=container' \
  --filter 'container=events-lab-010' \
  --format '{{.Time}} {{.Type}} {{.Action}} {{.Actor.ID}}'
```

Terminal A waits quietly. Filtering by container name reduces noise; if your environment omits expected events, try dropping the `container=...` filter and spotting matching events by name/ID. Trailing backslashes are Unix shell line continuations; in PowerShell, run on **one line** or use PowerShell's backtick continuation.

### Step 3 — Terminal B: Create, Stop, and Remove the Container

```bash
docker run -d --init --name events-lab-010 alpine:3.21 sleep 120
docker ps --filter 'name=^/events-lab-010$'
docker stop --time 5 events-lab-010
docker rm events-lab-010
```

These commands typically emit events related to `create`, `start`, signaling/stopping, `die`, `stop`, and `destroy`. Exact event lists vary; `--init` runs a tiny init process that forwards stop signals cleanly to `sleep`. Using `docker stop` is an **intentional stop**, not a simulated app crash.

In Terminal A's output, note the container ID and chronological sequence. If the image was not cached, an `image pull` event also occurred on the Engine, though it is **hidden** by `--filter 'type=container'`.

### Step 4 — Correlate and Finish Observing

After `docker rm`, `docker inspect events-lab-010` fails because the object is gone; the `destroy` event confirms deletion without letting you inspect full old metadata afterward. Always gather `docker inspect` **before** removing a container if config details matter. For this lab, the container ID and events suffice.

Interrupt Terminal A with `Ctrl+C`. The test container is removed in Terminal B, while the Alpine image may remain cached. Do not run `docker system prune` just to clean up one deleted container.

### Step 5 — Check Your Understanding

1. Which event shows Docker **created** the container? `create`.
2. Which event shows the container started running yet **does not prove** the app is ready? `start`.
3. After removing the container, why does `docker ps -a` omit it? Because the object was destroyed; `destroy` may still sit in recent event history.
4. Does a `die` event tell you which business-logic error occurred? No; you need logs and other diagnostics.
5. If Terminal A and B use different Docker contexts, why do no events appear? They are connected to **two separate daemons**.

## 10. Lab B: Networks and Volumes Have Independent Lifecycles

**Objective:** verify that networks and volumes are Engine objects independent of containers. Run only on a test Engine using unused names.

### Step 1 — Terminal A: Watch by Object Type

To watch only networks:

```bash
docker events --filter 'type=network'
```

To watch volumes, open a second session or swap the filter:

```bash
docker events --filter 'type=volume'
```

These are live streams; start watching before creating objects to catch new events.

### Step 2 — Terminal B: Create the Objects

```bash
docker network create events-net-010
docker volume create events-vol-010
docker network inspect events-net-010
docker volume inspect events-vol-010
```

Corresponding `create` events appear on each stream. `inspect` reveals current config and metadata that raw events omit.

### Step 3 — Run and Auto-Remove a Container Using Those Objects

```bash
docker run --rm --name events-use-010 \
  --network events-net-010 \
  --mount type=volume,src=events-vol-010,dst=/data \
  alpine:3.21 sh -c 'echo event-demo > /data/example.txt'
```

The container uses both the network and volume and then auto-removes on exit; the named volume **persists**. Depending on Engine and drivers, you may observe events for network attachment, volume mount, or unmount. Do not assume every environment emits the exact same sequence.

### Step 4 — Clean Up the Two Created Objects

Only after confirming these are lab objects holding no needed data:

```bash
docker network rm events-net-010
docker volume rm events-vol-010
```

`docker volume rm` deletes the volume's data, including `example.txt`. Corresponding `destroy` events may appear. **Never** run these on volumes holding real data. End `docker events` sessions with `Ctrl+C`.

Key lesson: **a removed container does not imply a removed named volume**; networks and volumes have independent lifecycles. Knowing whether an object was ever deleted requires collected events/history; `docker volume ls` alone only reflects current state.

## 11. Incident Investigation Scenarios Using Events

### 11.1 Container Crashing and Restarting Continuously

Observe:

```bash
docker events --filter 'type=container' --filter 'event=die'
```

Repeated `die` followed by `start` for the same container ID indicates a restart loop. Cross-check:

```bash
docker ps -a
docker inspect --format 'RestartCount={{.RestartCount}} ExitCode={{.State.ExitCode}} OOMKilled={{.State.OOMKilled}}' my-container
docker inspect --format '{{json .HostConfig.RestartPolicy}}' my-container
docker logs --tail 100 my-container
```

If the container was deleted, `inspect`/`logs` will fail; rely on centralized logs, stored events, and prior monitoring data.

Analysis may point to a non-zero exit code, OOM, or restart policy behavior. **Never** blame the restart policy itself as the root cause: it is likely responding properly to a crashing process.

### 11.2 Container Is Running Yet the Application Fails

If an API returns HTTP 500 continuously without any `die` event, that **does not** mean the API is healthy. Docker events track object lifecycles, not individual request outcomes. Pair with application logs, healthchecks, error metrics, and traces.

When `HEALTHCHECK` is configured, health transitions can emit `health_status: unhealthy` or `health_status: healthy`. Standalone Docker Engine **does not automatically restart a container solely because it becomes unhealthy**; pair with monitoring, app error handling, or an orchestrator if needed.

### 11.3 OOM, Kill, and Signals

An `oom` event or `kill`/`die` sequence is a strong investigative clue. Even so, exit code `137` corresponds generally to `SIGKILL` and **is not enough on its own to confirm OOM**. Check `State.OOMKilled`, memory limits, kernel/host logs, and memory metrics before raising limits or hunting for a leak.

Similarly, `docker stop` generates events related to `kill` (sending SIGTERM), `die`, and `stop`. Seeing `kill` alone does not prove someone forcefully killed the container improperly.

### 11.4 Compose Service Recreated

When updating a Compose service, the old container may stop and be removed while a new container is created with a **different ID**, even though the service name stays the same. Filtering by `container=<name>` or project labels helps track activity, yet always record **container ID + image reference + timestamp** so you do not confuse a restart of one container with a full container recreation.

To trace why a deployment recreated a container, reconstruct the timeline with events and then check Compose config, image digests, CI deployment logs, and infrastructure changes. Events alone do not identify the Git commit or deployer.

### 11.5 Network or Volume "Disappeared"

If a container loses access to a service, network `disconnect` events help pinpoint when its endpoint was detached. If a volume disappears from `docker volume ls`, retained `destroy` events aid investigation, though they cannot restore data. Pair with host/volume-driver evidence and backups.

Never run broad `prune` commands immediately upon spotting an error; cleanup deletes objects and destroys forensic evidence.

## 12. Integrating `docker events` into Centralized Monitoring

In multi-Engine environments, watching a terminal works only for immediate ad-hoc debugging. An observability pipeline can run collectors connected to the Engine API or `docker events --format '{{json .}}'`, enrich records with metadata, and ship them to central storage.

```mermaid
flowchart LR
    E1["Docker Engine A"] --> C1["Collector A"]
    E2["Docker Engine B"] --> C2["Collector B"]
    C1 --> Q["Event ingestion system"]
    C2 --> Q
    Q --> ST["Storage / search"]
    ST --> AL["Alerts / dashboards"]
    ST --> IR["Incident investigation"]
```

### 12.1 What Should Be Collected?

A useful collected record typically includes:

- **Engine/host ID** and environment (dev/staging/production), because identical container names can exist on multiple Engines.
- **Object Type, Action, Actor.ID, Attributes**, including container name, image, and labels when available.
- **Daemon origin timestamp** and **collector ingestion timestamp**, revealing latency, clock skew, or collection outages.
- **Collector/parser version metadata**, preventing mis-merged schemas.
- Collection health metrics such as reconnects, dropped streams, or buffer overflows so you monitor **data pipeline reliability** as well.

### 12.2 Design Limitations to Account For

- **Persistence:** the event stream only holds what fits in the daemon buffer/live session; long-term retention requires shipping to external storage.
- **Interruptions:** collectors can disconnect or daemons can restart. Reconnecting with `--since` helps recover recent events, though finite buffers mean recovery **is not guaranteed** for all missed events.
- **Duplicates:** re-reading a time range can deliver duplicate events. Collectors should deduplicate or process idempotently—never assume exactly-once delivery.
- **Ordering:** never merge streams from multiple Engines and infer strict global causality from timestamps alone. Synchronize clocks and correlate via deployment/trace IDs where possible.
- **Security:** the Docker socket is a high-privilege API, especially on rootful daemons; avoid casually mounting the socket into collectors or granting broad access. Use secure endpoints and least privilege.
- **Sensitive metadata:** attributes, labels, image names, hostnames, or internal IDs can reveal architecture details. Protect streams, restrict access, and sanitize data before publishing widely.
- **System load:** filter at the source when appropriate and cap active sessions/event rates, especially in environments rapidly churning short-lived containers.

### 12.3 Evidence-Based Alerting

Practical alerting examples:

| Event Signal | What to Correlate to Avoid False Positives | Action |
| --- | --- | --- |
| Frequent `die` events for the same container | `RestartCount`, restart policy, exit codes, app logs | Investigate restart loop; roll back if triggered by a bad deploy |
| `oom` or `OOMKilled` | Memory usage over time, limits, kernel logs | Investigate memory leak or adjust limits |
| Persistent `health_status: unhealthy` | Health endpoint, app metrics, dependency health | Assess readiness impact and resolve root cause |
| `destroy` of a critical volume | Deployment history, volume name/driver, backups | Investigate data loss and restore per runbook |
| Unexpected container created in production | Project labels, image digest, audit/deploy records | Verify whether operation was authorized and valid |
| Excessive container churn | Schedulers/CI, short-lived jobs, autoscaling | Separate expected scaling from runaway loops |

An event serves as a **triggering input** for alerts, yet needs workload context and complementary telemetry before drawing conclusions. Never treat Docker Engine events as the **sole legal/compliance audit trail** for operator attribution.

## 13. Common Misconceptions

| Misconception | Accurate Explanation |
| --- | --- |
| "`docker events` prints nothing, so Docker isn't running." | It may simply be waiting for new events; verify `docker version`, context, and trigger a test event. |
| "`docker events --since 1d` returns every event from the last day." | The daemon history buffer is finite; older events may already have been evicted. |
| "`start` means the application is ready for traffic." | `start` only indicates the container started; verify readiness/health and app checks. |
| "No `die` event means the app has no errors." | The app may throw business errors or deadlock while PID 1 stays running. |
| "Container `destroy` means its volume was also deleted." | Named volumes have an independent lifecycle and are deleted only by explicit action. |
| "A `kill` event always means OOM or an attack." | Signals are also sent during normal `docker stop`; verify metadata and other evidence. |
| "`docker logs` and `docker events` are the same." | Logs capture program output; events capture Engine object state changes. |
| "Watching one Engine covers the entire cluster." | Each daemon has its own local scope; aggregate across sources or watch the orchestrator. |
| "JSON events always include a fixed `name` field." | Attributes vary by object type and action; parsers must tolerate missing keys. |
| "An event alone tells you who clicked delete." | Engine events do not always carry operator identity; use separate audit, CI, and SSH logs. |

## 14. Self-Check Questions

1. **Where does `docker events` get its data?** From the Docker daemon of the Engine the CLI is connected to via the Engine API.
2. **How do `docker events` and `docker logs` differ?** Events record object lifecycle changes; logs capture application output collected by the logging driver.
3. **Why check `docker context show` before watching events?** To confirm which Engine you are streaming from, as separate Engines maintain separate event histories.
4. **How do you filter only container `die` events?** `docker events --filter 'type=container' --filter 'event=die'`.
5. **Does `--since 10m` guarantee returning every event from the past ten minutes?** No, because the daemon keeps only a bounded history buffer.
6. **What does `--until` do?** Sets an upper time bound on the query so the command exits cleanly after the requested window.
7. **Which field links events belonging to the same container?** `Actor.ID`, paired with Engine ID when aggregating multiple daemons.
8. **A container emitted `start` yet returns HTTP 500 continuously. What should you check?** Check application logs, healthchecks, metrics/traces, and runtime config; `start` does not mean healthy.
9. **Is an `oom` event or exit code `137` enough to prove a memory leak?** Not yet; verify metrics, `OOMKilled`, resource limits, and appropriate logs.
10. **Does a container `destroy` event remove its named volume?** Not by default; volumes are managed and deleted separately per their own lifecycle.
11. **If a collector disconnects for an hour, will `--since 1h` always recover all missed data?** No; the finite buffer may drop events, so collectors must report data gaps.
12. **Why aren't Docker events a complete audit system?** They do not consistently provide operator identity, approval context, immutable storage, or guaranteed retention of every event.

**Key takeaway:** `docker events` observes **operations and state transitions across Docker Engine objects**. Select the right context, filter by type/action/object, track IDs and timestamps, and **correlate with `inspect`, `logs`, metrics, and deployment records** to pinpoint root causes. When long-term history or reliable alerting is needed, collect and store events outside the daemon with gap detection and tight access controls.
