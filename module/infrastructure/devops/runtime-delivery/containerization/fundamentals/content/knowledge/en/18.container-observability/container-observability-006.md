# Tracking Container Create, Start, Stop, and Remove Events with docker events

The Docker Engine emits events whenever resources are created, modified, or removed. The `docker events` command opens an event stream from the daemon connected to the Docker CLI, allowing operators to track the lifecycle of containers, images, networks, volumes, and other objects. For containers, events such as `create`, `start`, `die`, `stop`, and `destroy` mark key milestones from container creation until the process exits and the container is deleted.

The event stream is valuable for monitoring, incident investigation, and operational automation. However, it is not a durable audit log: the daemon retains only a limited number of recent events for replay, connections can drop, and events do not contain full application logs or every user action. Production environments should forward necessary events to centralized storage, combined with container logs, metrics, deployment records, and platform audit logs.

In the **Observing Operational State, Logs, and Traces** chapter, learners study how to observe container state and collect operational traces. This content belongs to the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, where learners practice packaging, distributing, and running images while managing networking, storage, resources, security, and deployment lifecycles.

## 1. What Are Docker Events?

Docker events form an event stream exposed by the Docker daemon through the Docker API. The command:

~~~bash
docker events
~~~

holds a connection to the daemon and prints new events as they happen. It does not track containers alone; it can receive events across multiple resource types such as images, networks, volumes, plugins, services, or the daemon itself depending on event type and Engine version.

For containers, events reflect lifecycle transitions or administrative actions. Common actions include:

| Action | General Meaning |
|---|---|
| `create` | Container is created from an image and configuration |
| `attach` | Client attaches to the container's I/O streams |
| `start` | Container is started |
| `restart` | Container is restarted via command or policy |
| `pause` | Processes inside the container are paused |
| `unpause` | Processes are resumed |
| `kill` | Daemon sends a signal to the container process |
| `die` | Container's main process has exited |
| `stop` | Container stop operation completes |
| `destroy` | Container is removed from the daemon |
| `rename` | Container name is changed |
| `oom` | Container encountered an out-of-memory event recorded by the daemon |
| `health_status` | Health check status changed |

Exact action lists and details depend on the Docker Engine version. Refer to the Docker API documentation or test against your running Engine version.

### 1.1. Events Differ from Current State

An event describes something that happened at a specific point in time. Current state is the cumulative result of subsequent actions.

For example:

- `create` indicates the container was created, not necessarily that it is running.
- `start` indicates the container was started at that moment.
- `die` indicates the main process ended; the container object may still exist in an `exited` state.
- `destroy` indicates the container object was deleted from the daemon.

Looking at a single event cannot always tell you the current state. After a `start` event, the container might have died and restarted; after `stop`, it might have been started again. To check current state, query `docker ps` or `docker inspect`.

### 1.2. Which Daemon Does the Event Stream Belong To?

`docker events` monitors the Docker daemon selected by the active Docker CLI context and endpoint. If the context points to a remote host, the command receives events from that remote daemon, not the local machine running the terminal.

Check your context:

~~~bash
docker context show
docker context ls
docker info
~~~

During investigations, record the context, endpoint, and collection timestamp. If switching Docker contexts while monitoring, establish a connection to the proper daemon and avoid mixing events from multiple hosts without tagging their source.

## 2. Container Lifecycle Through Events

A simple flow when creating and running a container may look like:

~~~mermaid
flowchart TD
    A[docker create or docker run] --> B[create]
    B --> C[docker start or run continues]
    C --> D[start]
    D --> E[Process running]
    E --> F{Process exits?}
    F -->|Yes| G[die]
    F -->|Graceful stop| H[stop completed]
    G --> I[Container may still exist]
    I --> J[docker start or restart]
    J --> D
    I --> K[docker rm]
    K --> L[destroy]
~~~

This diagram illustrates typical milestones rather than a strict contract that every command always emits an identical sequence of events. Exact events depend on the operation, Engine version, container state, and how the process terminates.

### 2.1. `create`: Container Is Created

`docker create` creates a container without starting its main process:

~~~bash
docker create --name events-demo alpine:3.21 sleep 600
~~~

The daemon creates the container object and emits a `create` event. The container stays in the `created` state until started. You can check:

~~~bash
docker ps -a --filter name=events-demo
docker inspect -f '{{.State.Status}}' events-demo
~~~

With `docker run`, Docker performs creation and startup in a single CLI invocation, so observers typically see `create` followed closely by `start`.

### 2.2. `start`: Container Begins Running

Start the container:

~~~bash
docker start events-demo
~~~

The daemon emits a `start` event when the container is started. This event indicates the runtime transitioned the container into execution; it does not guarantee the application is ready to serve requests.

To determine readiness, combine health checks, application metrics, startup logs, or service-level probes. A `start` event is a lifecycle signal, not a readiness signal.

### 2.3. `die`: Main Process Exits

When the container's main process exits, the daemon emits a `die` event. Possible causes include:

- The application completed normally.
- The application returned a non-zero exit code.
- The process received `SIGTERM` or `SIGKILL`.
- The process encountered an error or crashed.
- The kernel OOM killer terminated the process in certain scenarios.

The `die` event may include an `exitCode` attribute and related metadata. This value helps guide investigation, though it does not replace application logs, kernel logs, or OOM status checks.

After `die`, the container object typically remains available for inspection, log reading, or restarting until removed.

### 2.4. `stop`: Container Stop Operation Completes

The command:

~~~bash
docker stop events-demo
~~~

normally sends `SIGTERM` to the main process and waits for the configured timeout; if the process does not exit, the daemon may send `SIGKILL`. Stopping can produce events such as `kill`, `die`, and `stop`.

Do not rely on a fixed event ordering across every Engine version and stop method. Examine the actual event sequence alongside timestamps, exit codes, and the issued operation. `stop` differs from `die` in meaning: `die` reflects that the process terminated; `stop` reflects completion of the daemon-level stop operation.

### 2.5. `destroy`: Container Is Removed

Once a container has stopped, the object can be deleted:

~~~bash
docker rm events-demo
~~~

The daemon emits a `destroy` event. After removal, `docker inspect` by container name or ID no longer returns that object. If `docker rm -f` is run on a running container, the daemon may stop the process before removing it; observe actual emitted events rather than assuming only `destroy` appears.

Deleting a container does not mean all related data is removed. Named volumes, bind mounts, images, and log drivers have independent lifecycles. To see what data remains, inspect volumes, mounts, images, and logging systems.

## 3. Streaming Events Live

### 3.1. Watching All Events

~~~bash
docker events
~~~

The command stays connected and waits for new events. Stop it with Ctrl+C. Without filters, output can include many resource types and multiple workloads sharing the same daemon.

### 3.2. Watching Containers Only

~~~bash
docker events --filter type=container
~~~

The `type=container` filter restricts output to container events. This is a good starting point when tracking container lifecycles without image, network, or volume noise.

### 3.3. Watching a Single Container

You can filter by name or ID:

~~~bash
docker events --filter type=container --filter container=events-demo
~~~

Container name works well when watching a service with a stable name. For long-term investigations, the full ID or ID recorded in deployment records reduces confusion when a container is deleted and recreated with the same name.

### 3.4. Watching a Specific Action

For example, watch only `start` events:

~~~bash
docker events --filter type=container --filter event=start
~~~

Watch process exits:

~~~bash
docker events --filter type=container --filter event=die
~~~

Watch deletions:

~~~bash
docker events --filter type=container --filter event=destroy
~~~

Different filters can be combined to narrow the stream. When multiple actions are needed, run a consumer with tested filter combinations or run separate queries. Verify filter-combination rules for your CLI version; do not assume repeated filters with the same key always follow AND semantics.

### 3.5. Filtering by Compose Project Label

Compose attaches a project label to resources it manages. You can filter events by label:

~~~bash
docker events --filter type=container --filter label=com.docker.compose.project=orders-staging
~~~

This is helpful when multiple stacks share a Docker daemon. If the Compose file defines custom service labels, you can filter by those labels to monitor a specific group of workloads.

Labels help categorize events, but they are not a security boundary. Any client with Docker API access can observe daemon events according to its granted permissions.

## 4. Querying Events by Time Window

`docker events` supports time bounds with `--since` and `--until`.

### 4.1. Fetching Recent Events

For example, fetch events from the past hour:

~~~bash
docker events --since 1h --filter type=container
~~~

`--since` accepts timestamps or duration strings supported by the Docker CLI. This query is useful right after noticing a container stopped and wanting to see events leading up to it.

### 4.2. Selecting Specific Timestamps

~~~bash
docker events \
  --since '2026-12-01T08:00:00' \
  --until '2026-12-01T09:00:00' \
  --filter type=container
~~~

Timestamps must be interpreted consistently with your time zone and CLI-supported formats. During multi-host incident investigations, normalize timestamps to UTC and keep host clocks synchronized to compare events accurately.

### 4.3. Streaming Live from a Past Timestamp

~~~bash
docker events --since 10m --filter type=container
~~~

This fetches still-queryable events from the recent window and continues streaming new events. It is convenient for starting a consumer after a deployment or recovering from a brief disconnection.

### 4.4. Event History Limits

The Docker daemon keeps only a limited number of recent events available for replay; Docker CLI documentation notes a limit of the last 256 events. Consequently, `--since` does not provide unlimited historical querying. If many events occur while a consumer is offline, older events may drop out of the replay window.

Do not use `docker events` as the sole audit source for long-term retention requirements. When reliable history is required, stream events to an external system and persist them with proper retention, access control, and consumer health monitoring.

## 5. Reading Event Structure

Default output typically displays timestamp, object type, ID or name, action, and selected attributes. Illustrative example:

~~~text
2026-12-01T08:10:12.123456789Z container create 9f... (image=alpine:3.21, name=events-demo)
2026-12-01T08:10:13.123456789Z container start 9f... (image=alpine:3.21, name=events-demo)
2026-12-01T08:20:13.123456789Z container die 9f... (exitCode=0, image=alpine:3.21, name=events-demo)
2026-12-01T08:20:14.123456789Z container destroy 9f... (image=alpine:3.21, name=events-demo)
~~~

This is an illustrative example, not a fixed output format across every version. Key fields to know:

| Field | Meaning |
|---|---|
| `time` | Unix timestamp in seconds |
| `timeNano` | Timestamp with nanosecond resolution |
| `Type` | Object type, e.g., `container`, `image`, `network`, or `volume` |
| `Action` | Action or event that occurred |
| `Actor.ID` | ID of the object generating the event |
| `Actor.Attributes` | Attributes such as `name`, `image`, `exitCode`, or labels if present |
| `scope` | Daemon/event scope, e.g., `local` or `swarm` depending on object |

Not every event carries every attribute. A `destroy` event may include name and image; a `die` event may include `exitCode`. Consumers must handle missing fields, new fields, and compatible schema changes.

### 5.1. Actor ID and Container Name

Container names can be changed with `docker rename` and reused once an old container is removed. The ID identifying a specific container is more stable than its name across the object lifecycle.

When storing events, keep:

- Docker context or daemon identity.
- Full `Actor.ID` if available.
- `Actor.Attributes.name`.
- Image reference or image ID if available.
- Original timestamp.
- `Action` and `Type`.
- Labels linking to the Compose project or deployment.

Do not record only the container name, because repeated deployments can reuse the same name.

### 5.2. `exitCode` and Signals

The `die` event may contain `exitCode`. Code `0` typically signals a successful process exit; non-zero codes must be cross-referenced with the application. Certain stop or kill operations may include a signal attribute in the associated event.

Exit code `137` typically suggests `SIGKILL` but does not prove the container was OOM-killed. Check `State.OOMKilled` via `docker inspect`, cgroup memory events, and kernel logs. Exit code `143` is often associated with `SIGTERM`, though an application can return a similar code itself; cross-check `kill` events and logs.

### 5.3. Timestamps and Precision

`time` typically represents Unix epoch seconds; `timeNano` offers higher resolution. When ordering closely spaced events, `timeNano` helps sort within the precision provided by the daemon.

Host clocks can drift across nodes. In multi-daemon setups, store both the origin timestamp and the collector ingestion timestamp along with source identity so transmission delay is not confused with event occurrence time.

## 6. Using `--format` for Automated Processing

`docker events` supports `--format` with Go templates. To emit each event as JSON:

~~~bash
docker events --format '{{json .}}'
~~~

JSON works well for log collectors or parsing scripts. For example, pipe it into a tool reading line-delimited JSON:

~~~bash
docker events --format '{{json .}}' --filter type=container
~~~

When building a consumer, never assume JSON key ordering or that every field is always present. Parse structurally, handle optional fields gracefully, and retain controlled raw payloads for investigations.

### 6.1. Selecting Specific Fields

Go templates can extract specific fields:

~~~bash
docker events --format '{{.TimeNano}} {{.Type}} {{.Action}} {{.Actor.ID}}'
~~~

To view attributes:

~~~bash
docker events --format '{{json .Actor.Attributes}}'
~~~

Selective output reduces volume, though it does not eliminate sensitive data if attributes contain labels or metadata with secrets. Never store secrets in container labels; labels are generally readable through the Docker API.

### 6.2. Writing Events to a File

You can append JSON output to a host file:

~~~bash
docker events --format '{{json .}}' --filter type=container >> container-events.jsonl
~~~

This is only a simple example. Local files can be lost if the host fails, fills its disk, or misconfigures log rotation. In production, use a collector managing reconnects, buffering, rotation, permissions, and forwarding to durable storage.

## 7. Common Filters

`docker events` supports filtering by object type and attributes. Common filters:

| Filter | Purpose |
|---|---|
| `type=container` | Container events only |
| `event=start` | `start` actions only |
| `event=die` | `die` actions only |
| `container=NAME_OR_ID` | Limit to a specific container |
| `image=IMAGE` | Limit to a specific image |
| `label=KEY` | Objects having label key |
| `label=KEY=VALUE` | Objects matching label key and value |
| `type=network` | Network events |
| `type=volume` | Volume events |
| `type=image` | Image events |
| `scope=local` | Local-scope events where supported |
| `scope=swarm` | Swarm-scope events where supported |

Examples:

~~~bash
# Start events for a single container
docker events --filter type=container --filter event=start --filter container=orders-api

# Events related to a specific image
docker events --filter type=container --filter image=example/orders-api:1.0

# Containers belonging to a Compose project
docker events --filter type=container --filter label=com.docker.compose.project=orders-staging

# Network events
docker events --filter type=network
~~~

Filters cut down noise, yet overly narrow filters can hide clues needed for debugging. When investigating an unexpected incident, start with `type=container` or unfiltered over a short window, then narrow by ID, label, and action.

## 8. Hands-On: Observing a Container Lifecycle

Open a first terminal:

~~~bash
docker events --filter type=container --filter container=events-demo
~~~

In a second terminal, create a container:

~~~bash
docker create --name events-demo alpine:3.21 sleep 600
~~~

Start it:

~~~bash
docker start events-demo
~~~

Stop it:

~~~bash
docker stop events-demo
~~~

Remove it:

~~~bash
docker rm events-demo
~~~

The monitoring terminal receives the corresponding events. Action names and attributes may vary slightly by Engine version and command. Repeat with `docker run` to see `create` and `start` occur back-to-back.

### 8.1. Testing Process Termination with an Exit Code

Run a container executing a command that exits with code 42:

~~~bash
docker run --name exit-demo alpine:3.21 sh -c 'exit 42'
~~~

The container exits and the `die` event may report `exitCode=42`. Check state:

~~~bash
docker inspect -f 'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' exit-demo
~~~

Remove the container after observing:

~~~bash
docker rm exit-demo
~~~

This experiment clarifies the difference between process termination and container object deletion.

### 8.2. Testing Restart

~~~bash
docker run -d --name restart-demo --restart unless-stopped alpine:3.21 sh -c 'while true; do sleep 30; done'
docker restart restart-demo
docker rm -f restart-demo
~~~

Observe events around the restart. A single restart can emit multiple stop and start related events; do not filter exclusively for `restart` and miss the `die`/`start` transitions.

## 9. Combining `docker events` with State and Logs

Events answer what action happened and when. Logs answer what the process wrote. Inspect answers current state and configuration. Metrics show how resources changed.

| Source | Best Suited Questions |
|---|---|
| `docker events` | When was the container created, started, died, stopped, or destroyed? |
| `docker ps` | Which containers are running or stopped? |
| `docker inspect` | What are the exit code, `OOMKilled`, health, mounts, and current config? |
| `docker logs` | What errors or messages did the application log before stopping? |
| `docker stats` | How are CPU, memory, network, and block I/O changing? |
| Kernel/system logs | Were there OOM kills, filesystem errors, or kernel faults? |
| CI/CD deployment records | Which version was released and who triggered the rollout? |

Example investigation of a stopped container:

1. Use the `die` event to identify the timestamp and container ID.
2. Run `docker inspect` if the object still exists to read exit code, `OOMKilled`, and state.
3. Run `docker logs --timestamps` to read logs around that timestamp.
4. Check cgroup memory events and kernel logs if OOM is suspected.
5. Cross-check deployment records, restart policies, and configuration changes.

Never conclude root cause solely from a `die` event. The event tells you the process ended, not always why.

## 10. The Event Stream Is Not a Complete Audit Log

`docker events` is designed to stream operational events from the daemon. It is not an immutable audit system and does not guarantee indefinite retention.

Limitations to understand:

- Only a limited number of recent events are replayable; Docker CLI notes a 256-event history limit.
- Disconnected consumers can miss events if they age out of the replay window.
- Daemon restarts, host reboots, or Docker context changes interrupt observation and continuity.
- Events do not necessarily identify the human user who initiated an action.
- Events do not contain full command output or application logs.
- Not every filesystem change or in-container behavior produces a Docker event.
- Event fields can vary by object type and Engine version.

When you need proof of who invoked which API call, use host audit logs, a Docker authorization layer, IAM systems, CI/CD audit trails, and corresponding administrative logs. `docker events` is only a complementary source for reconstructing operational sequences.

## 11. Building a More Reliable Event Consumer

A production consumer should include these components:

~~~mermaid
flowchart LR
    D[Docker daemon events API] --> C[Event collector]
    C --> N[Normalize and attach daemon identity]
    N --> Q[Buffer / queue]
    Q --> S[Log store / SIEM]
    Q --> A[Alerting and automation]
    C --> H[Health monitoring]
~~~

### 11.1. Reconnect and Overlapping Time Windows

Consumers must automatically reconnect when the socket or API connection drops. Upon reconnecting, query a recent time window with `--since` or the API `since` parameter to catch missed events. Because events may replay across overlapping windows, downstream processing must deduplicate.

There is no guarantee daemon replay will recover every event if downtime exceeds the history buffer. Monitor consumer lag and alert whenever replay limits are exceeded.

### 11.2. Deduplication

Docker event payloads do not necessarily carry a stable global event ID for deduplication across every version. Consumers can construct a composite key from daemon identity, `Actor.ID`, `Type`, `Action`, `timeNano`, and selected attributes. This reduces duplicates during replay, though it should not be treated as an absolute unique identifier if identical events occur back-to-back.

Store raw payloads with original timestamps and ingestion times to aid investigations. Do not discard events solely because they share the same container ID and action if they occurred at different timestamps.

### 11.3. Buffering and Backpressure

If the destination store slows down, consumers need bounded buffers and backpressure policies. If the buffer fills, record dropped event counts and fire an alert. Never silently drop events while reporting the consumer healthy.

### 11.4. Attaching Daemon Identity

`Actor.ID` identifies an object only within a daemon's scope. Two hosts generate different container IDs, and analytical pipelines must enrich events with normalized host/daemon identity, Docker context, or endpoint metadata.

Do not rely solely on a context name if names can change or be reused. Attach stable host identifiers from your organization's inventory.

## 12. Security When Collecting Docker Events

To call the Docker API, a client needs permission to access the daemon. On common rootful installations, access to the Docker socket effectively grants broad daemon control rather than read-only event access.

Do not mount `/var/run/docker.sock` into a monitoring container solely to read events without evaluating actual API exposure. If running a collector inside a container:

- Prefer a host-level agent or a dedicated administrative service.
- If socket access is required, isolate the collector in a trusted zone and restrict who can access it.
- Consider an API authorization proxy permitting only the `events` endpoint and strictly needed metadata endpoints.
- Do not assume mounting the socket `:ro` makes the Docker API read-only.
- Never expose the Docker API over unencrypted or unauthenticated TCP.
- Protect event output because attributes and labels can reveal internal details.
- Audit collector administration actions and event data access.

### 12.1. Labels Are Not a Secret Store

Labels are great for tagging projects, services, teams, or environments onto containers. However, labels appear in event attributes and `docker inspect`. Never put passwords, API tokens, or private keys in labels.

### 12.2. Restricting Event Reader Permissions

Events can expose internal image names, service names, mount paths, labels, networks, and runtime properties. Grant event read permissions based on operational role, and redact sensitive fields before forwarding to broadly accessible platforms.

## 13. Using Events in Alerting and Automation

Events can trigger automated responses, but avoid turning every event into an alert:

- `create` and `destroy` happen constantly during CI runs or autoscaling.
- `start`/`stop` are normal parts of rollouts.
- `die` is normal for batch jobs finishing cleanly.
- `oom` warrants investigation, but must be correlated with memory metrics and container state.
- `health_status` flipping to `unhealthy` may warrant sustained alerting rather than paging on a single transient event.

### 13.1. Alerting on Unplanned Container Stops

A rule can alert when a critical service emits a `die` event outside any corresponding deployment or maintenance window. To minimize false positives:

- Tag service criticality via non-sensitive labels.
- Correlate against deployment events and maintenance schedules.
- Check restart policy and restart counts.
- Use health checks or metrics to verify user impact.
- Group repeated events into a single incident instead of firing duplicate alerts.

### 13.2. Never Auto-Delete a Container Solely on a `die` Event

Automation that reacts to `die` by immediately deleting the container destroys evidence, logs, and inspection opportunities. For containers needing investigation, retain the object for an appropriate window and capture logs/state prior to cleanup.

For batch workloads, cleanup may be valid once exit codes, logs, and required metadata are archived. Base the decision on workload type and retention policy.

### 13.3. Correlating with Deployments

During a service rollout, `create`/`start`/`die`/`destroy` events appear in clusters. Attach deployment ID, commit SHA, and image digest to labels or deployment records so events map cleanly to versions. Never embed secrets in labels.

With multiple replicas, track `Actor.ID` per container and group by service label. This distinguishes a single replica restart from an entire stack replacement.

## 14. Other Related Event Types

Beyond container lifecycles, several other event types are useful:

| Type | Example Actions | Operational Meaning |
|---|---|---|
| `image` | `pull`, `tag`, `untag`, `delete` | Image was pulled, tagged, or removed |
| `network` | `create`, `connect`, `disconnect`, `destroy` | Network created or container joined/left network |
| `volume` | `create`, `mount`, `unmount`, `destroy` (varies by driver/version) | Volume lifecycle and mount operations |
| `daemon` | `reload` | Daemon configuration reloaded |
| `service` | `create`, `update`, `remove` (in Swarm mode) | Orchestrated service changes |
| `container` | `health_status` | Health check result changed |

Network `connect`/`disconnect` events help diagnose containers losing connectivity. Image `pull` events establish when a node fetched a new image. Volume events should be reviewed alongside storage driver settings and actual filesystem state.

## 15. Common Pitfalls When Using `docker events`

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Events from desired host are missing | Docker context points to another daemon | Check `docker context show` and active endpoint |
| Only recent events appear, no long history | Daemon event history is bounded | Stream events continuously to persistent storage |
| Consumer disconnects and misses events | Missing reconnect or outage exceeded replay window | Auto-reconnect, overlap replay, and alert on gaps |
| `die` appears without showing why | Events lack full root-cause details | Cross-check `inspect`, `logs`, cgroups, and kernel logs |
| Container shows `start` yet app isn't ready | `start` does not mean readiness | Use health checks and application probes |
| Same container name appears repeatedly | Old container deleted and recreated with same name | Track by `Actor.ID` and daemon identity |
| Output contains sensitive data | Labels/attributes hold improper metadata | Keep secrets out of labels; redact before forwarding |
| Containerized consumer requests Docker socket | Socket access exceeds event read-only needs | Run collector on host or via narrow API proxy |
| Stop events appear out of expected order | Multiple actions and state transitions interleave | Correlate timestamps, state, and actual commands run |

## 16. Monitoring and Investigation Workflow

1. Confirm the active Docker context and daemon endpoint.
2. Scope filters by type, container ID, project label, or action.
3. Start `docker events` with an appropriate time window.
4. Use `--format` JSON for forwarding or automated parsing.
5. Capture `timeNano`, `Type`, `Action`, `Actor.ID`, attributes, and daemon identity.
6. Upon abnormal `die`/`oom`/`health_status` events, capture `inspect` and `logs` immediately.
7. Cross-check cgroup metrics, kernel logs, and deployment records.
8. If a consumer disconnects, reconnect and replay an overlapping window.
9. Deduplicate carefully and alert if data gaps occur.
10. Persist events into durable storage with proper retention and access control.

## 17. Pre-Production Checklist

- Verified the correct Docker context and daemon.
- Understood that events record actions over time, not current state.
- Selected filters that reduce noise without hiding needed scope.
- Verified `create`, `start`, `die`, `stop`, and `destroy` actions on the target Engine version.
- Captured `Actor.ID`, daemon identity, timestamps, and necessary attributes.
- Handled optional fields and schema variations gracefully.
- Implemented reconnects, overlap replay, and event-gap detection.
- Configured buffering, backpressure, and alerts when the collector fails to ship data.
- Avoided treating Docker daemon event history as a long-term audit log.
- Forwarded critical events to centralized persistent storage.
- Avoided granting broad Docker socket access to collectors unnecessarily.
- Kept secrets out of labels and event metadata.
- Correlated events with logs, `inspect`, metrics, and deployment records.

## 18. Concluding Principles

`docker events` provides a stream from the Docker daemon to track container creation, execution, termination, stopping, and deletion milestones. Use `type`, `event`, `container`, and `label` filters to cut noise; use `since`/`until` to scope time windows; and use JSON formatting for shipping and analysis. During investigations, prioritize `Actor.ID`, daemon identity, and timestamps instead of relying solely on container names.

Events establish what happened and when, but they do not replace current state, application logs, metrics, or audit logs. Daemon history is bounded and consumers can lose events across disconnects. In production, continuously forward events to durable storage, monitor consumers, reconnect with overlap replay, and correlate events with other observability signals to reconstruct container lifecycles reliably.
