# Recording Hypotheses, Evidence, and Reproduction Steps Before Changing Configuration

In the **Common Container Troubleshooting** chapter, fixing an incident starts with an incident record clear enough for someone else to understand what happened, why the team suspects a cause, and how to test that claim. Changing configurations immediately after spotting a symptom risks destroying evidence, shifting multiple variables at once, or making the symptom vanish without knowing which change mattered.

Within **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, container incidents can originate in images, commands, runtimes, namespaces, cgroups, networking, volumes, file permissions, or external dependencies. A solid report separates observed facts from interpretations, records the exact image and configuration active at failure time, states a testable hypothesis, and defines a safe reproduction. Only after preserving evidence and defining an experiment should the team modify configuration in a controlled scope.

## 1. Why Document Before Making Changes?

Incidents often exist only within a transient state: containers restart, images update, volumes get replaced, logs rotate, or configs redeploy. Every hasty fix can erase the original state.

Documenting first helps you:

- Preserve state and traces from the time of failure.
- Separate root causes from downstream symptoms.
- Enable peers to verify your conclusions.
- Avoid changing many parameters at once and losing track of what worked.
- Create safe reproduction conditions.
- Compare before and after states objectively.
- Learn lessons and prevent recurrence.

A note like "container wouldn't run, bumped memory to 2 GiB and it worked" is not an investigation record. It omits how much memory was used, whether an OOM event occurred, which image ran, what the prior limit was, what load existed, and why 2 GiB is appropriate.

A verifiable record states: which container failed, when, observed symptoms, relevant metrics, hypotheses, supporting and contradicting evidence, reproduction steps, tested changes, and re-measured results.

## 2. Distinguishing Events, Observations, Interpretations, and Hypotheses

Keep these four concepts distinct:

- **Event:** something that happened with a timestamp—e.g., container transitioned to `Exited` at `10:42:18`.
- **Observation:** data gathered from a tool or system—e.g., exit code `137` and `OOMKilled` is `true`.
- **Interpretation:** meaning inferred by the investigator from data—e.g., the process was likely killed by the kernel due to memory pressure.
- **Hypothesis:** a testable explanation—e.g., a 256 MiB memory limit is insufficient for the application's native memory peak during startup.

Example:

| Type | Record |
|---|---|
| Event | API restarted three times between 10:40 and 10:43 |
| Observation | Two exits had exit code `137`; latest had `OOMKilled=true` |
| Interpretation | Evidence indicates container termination by OOM in at least two runs |
| Hypothesis | Peak memory during cache warmup exceeds the 256 MiB cgroup limit |
| Verification | Collect `memory.current`, `memory.events`, and startup load in reproduction |

Never record interpretations as facts. "Database is slow" is only a hypothesis when current data only shows API timeouts. The cause could be DNS, networking, connection pools, CPU throttling, or overly tight timeout settings.

### 2.1. Writing Verifiable Observations

A strong observation answers:

- Which component was measured?
- Which tool or data source reported it?
- What value and unit were observed?
- At what timestamp or time range?
- In which environment?
- What limits or margins of error apply?

Vague example:

~~~text
High CPU and app is slow.
~~~

Better example:

~~~text
Between 10:41:00-10:46:00 UTC+7, docker stats on container
catalog-api recorded CPU fluctuating between 185%-205%. During the
same window, p95 latency on /orders rose from 180 ms to 1.4 s.
Container ID and image digest are recorded in the deploy log.
~~~

The second example captures metrics, time window, units, and correlation. It still does not prove high CPU caused the slowness; further evidence and experiments are needed.

### 2.2. Never Mix Measured Data with Commentary

In an incident record, separate "Evidence" and "Tentative Interpretation" columns. Example:

| Evidence | Tentative Interpretation |
|---|---|
| DNS lookup from API returns database service IP | Service-name DNS resolved at test time |
| TCP connect to `database:5432` times out | Path or target service did not respond within timeout |
| Database logs show `recovery in progress` | Database has not finished recovery yet |
| API restarted after 3 connect timeouts | App may exit when dependencies are not ready |

This tells readers what was measured versus what remains to be proven.

## 3. Defining Incident Scope and Impact

Before hunting for root causes, define the exact blast radius. A failure affecting one replica differs from one hitting an entire service or cluster.

Record:

- Affected service, project, or workload.
- Container ID and container name.
- Host or node running it.
- Environment: development, staging, or production.
- Region, availability zone, or cluster if applicable.
- Application version and image digest.
- Start time, detection time, and recovery time.
- Number of impacted replicas vs. healthy replicas.
- Impacted user functionality.
- Severity: failed requests, higher latency, stale data, or downtime.
- Whether other workloads on the same host exhibit similar symptoms.

### 3.1. Narrowing by Observed Scope

| Observed Scope | Initial Investigation Direction |
|---|---|
| Single container | Command, process, local filesystem, resource limit, or instance-specific state |
| All replicas of one service | Image/config rollout, shared dependency, network policy, or secret |
| Multiple services on one host | Host resource pressure, daemon, kernel, storage, or host networking |
| Multiple nodes across a cluster | Control plane, shared storage, DNS, registry, or shared infrastructure |
| Single region or user cohort | Routing, load balancer, zonal dependency, or regional data |

These are starting priorities, not conclusions. A shared-dependency bug may appear on only one replica initially due to traffic skew or timing.

### 3.2. Document Unknowns Explicitly

You do not need complete answers before starting the record. List gaps openly:

~~~text
Confirmed:
- Only replica api-2 is restarting.
- The other two replicas continue serving requests.
- Image digest is identical across all three replicas.

Unconfirmed:
- Whether host api-2 has memory pressure.
- Whether api-2's volume has different ownership.
- Whether errors began before or after the latest secret rotation.
~~~

Listing unknowns guides the next collection steps without turning guesses into facts.

## 4. Recording Exact Container and Image Identifiers

Container names can be reused. Mutable tags like `latest` can move to different digests over time. Reproduction requires identifying the exact artifact and instance that failed.

Collect at minimum:

- Full container ID.
- Container name and Compose project/service if applicable.
- Image reference and image ID.
- Registry digest of the running image.
- Platform/architecture.
- Creation time, `StartedAt`, `FinishedAt`.
- Hostname or node.
- Docker Engine/runtime version if relevant.
- Restart count and exit code.

Useful commands:

~~~bash
docker ps -a --no-trunc
docker inspect api
docker image inspect example/api:1.4.2
docker version
docker info
~~~

Extract compact fields:

~~~bash
docker inspect --format 'ID={{.Id}} Name={{.Name}} Image={{.Image}} Status={{.State.Status}} Exit={{.State.ExitCode}}' api
~~~

Get container's image ID:

~~~bash
docker inspect --format '{{.Image}}' api
~~~

Get image metadata:

~~~bash
docker image inspect --format 'ID={{.Id}} OS={{.Os}} Arch={{.Architecture}} User={{.Config.User}}' example/api:1.4.2
~~~

For exact reproduction, use immutable digests where provided by the registry. Never rely solely on mutable tags without recording the resolved digest.

### 4.1. Image Digest vs. Tag

A tag is a readable label like `example/api:1.4.2`. A digest identifies the exact content of an image manifest or index. If a tag is re-pushed, the same tag points to different content.

Record both:

~~~text
Image reference: registry.example.com/catalog/api:1.4.2
Resolved digest: sha256:...
Platform: linux/amd64
~~~

Never fabricate placeholder digests in incident records. If not yet retrieved, mark `"not yet collected"` and state where to check.

### 4.2. Container ID vs. Service Name

In Compose, the service name stays constant across recreations while the container ID changes. When comparing logs or metrics, track the exact instance and timestamp.

Record service name for role, container ID for instance, and image digest for artifact.

## 5. Saving Effective Configuration at Failure Time

A Dockerfile describes only image defaults. Actual runtime container config reflects `docker run` flags, Compose merges, runtime overrides, and environment injection.

Configuration groups to record:

- `Entrypoint`, `Cmd`, `Path`, and `Args`.
- Working directory and user.
- Environment variable names and presence; never record plaintext secrets.
- CPU, memory, swap, and PIDs limits.
- Restart policy and health check.
- Network mode, network membership, and port mappings.
- Mounts, volume sources/destinations, and read-only flags.
- Capabilities, security options, and read-only root filesystem.
- DNS, hostname, and resolver settings if relevant.

Use `inspect`:

~~~bash
docker inspect api
~~~

Export selected fields:

~~~bash
docker inspect --format 'Path={{.Path}} Args={{json .Args}} User={{.Config.User}} Workdir={{.Config.WorkingDir}} Restart={{.HostConfig.RestartPolicy.Name}} Memory={{.HostConfig.Memory}} NanoCpus={{.HostConfig.NanoCpus}} PidsLimit={{.HostConfig.PidsLimit}}' api
~~~

Never paste full `inspect` dumps into public tickets if they may expose environment variables, mount paths, or sensitive details. Select needed fields and review before sharing.

### 5.1. Resolved Compose Configuration

With Compose, view the merged and interpolated configuration:

~~~bash
docker compose config
~~~

This command can print interpolated secrets or credentials. Store only redacted output or extract non-sensitive snippets. Record the Compose version and all override files applied.

Distinguish among:

- Source Compose files.
- Values after environment interpolation.
- Actual created container config.
- Effective values read by the app after framework precedence rules.

To verify what actually took effect, inspect both container metadata and safe app diagnostics.

### 5.2. Recording Configuration Before and After Deploy

If an incident started right after deployment, record:

- Before and after image digests.
- Commit/source revisions.
- Dockerfile or Compose diffs.
- Environment/config revisions.
- Secret version or rotation timestamp (never secret values).
- Resource limit changes.
- Network, volume, or policy changes.
- Rollout timestamp and first error timestamp.

Never write simply `"just deployed"`. State exactly what changed, when, and which workloads received it.

## 6. Collecting Logs, Events, and Timestamps

Logs supply application context, while events capture runtime state transitions. Both complement each other.

### 6.1. Container Logs

~~~bash
docker logs --timestamps --tail 300 api
docker logs --since 15m api
~~~

Notes:

- Preserve timestamps.
- Specify timezone.
- Collect windows before and after the failure.
- Capture logs from prior restart attempts.
- Note the logging driver and retention limits.
- Distinguish application logs from daemon logs.
- Mask tokens, passwords, session IDs, and personal data.

If the app writes logs to files instead of `stdout`/`stderr`, note the log path and storage location. Never assume `docker logs` holds every log produced by the app.

### 6.2. Docker Events

Query events over a time window:

~~~bash
docker events --since 15m --until 0m
~~~

Events trace container `create`, `start`, `die`, `stop`, `kill`, `health_status`, and related actions. Event retention and detail depend on daemon/runtime; collect early while the incident is fresh.

Filter by container where helpful:

~~~bash
docker events --filter container=api --since 15m
~~~

Because container names can be reused, prefer exact container IDs.

### 6.3. Time Synchronization

When merging logs from multiple sources, skewed clocks distort event ordering. Record:

- Displayed timezone.
- Timestamp source.
- Originating host/node.
- Known clock skew.
- Collection time range.

If one system logs UTC and another logs local time, normalize for analysis while keeping raw timestamps in the evidence.

### 6.4. Building a Timeline

Example:

| Time (UTC+7) | Source | Event |
|---|---|---|
| 10:00:00 | Deployment log | Started rollout of new image |
| 10:01:12 | Docker event | Container `api-2` started |
| 10:01:14 | Application log | Database connection timed out |
| 10:01:16 | Docker event | Container `api-2` died, exit `1` |
| 10:01:20 | Runtime metadata | Restart count incremented |
| 10:02:05 | Monitoring | API error rate climbed |

A timeline does not prove causality; it aligns clues and prioritizes which hypotheses to test first.

## 7. Collecting Metrics and Resource State

Metrics test hypotheses about CPU, memory, I/O, network, or task counts. Single points are rarely sufficient; gather a window around the incident.

### 7.1. `docker stats`

~~~bash
docker stats --no-stream api
~~~

If the failure already passed, live usage may no longer reflect failure conditions. Query historical monitoring metrics if configured. Never infer memory usage at OOM time from readings taken after a restart.

### 7.2. Checking OOM and Restarts

~~~bash
docker inspect --format 'Exit={{.State.ExitCode}} OOMKilled={{.State.OOMKilled}} Restarts={{.RestartCount}}' api
~~~

On Linux cgroup v2, `memory.current`, `memory.max`, and `memory.events` inspect usage, caps, and OOM events. Confirm the exact cgroup path and parent hierarchy.

### 7.3. CPU and Throttling

High CPU% alone does not prove CPU starvation. Record quotas, weights, cpusets, throttling counters, latency, and throughput. On cgroup v2, `cpu.stat` and `cpu.max` provide additional evidence.

### 7.4. Network and Storage

For network hypotheses, record RX/TX, connection errors, DNS outputs, timeouts, retransmissions, or plugin metrics. For storage, record block I/O, latency, queue depth, filesystem usage, and volume driver metrics.

Never substitute `NET I/O` for latency or `BLOCK I/O` for volume capacity. Every metric must include name, unit, source, and sampling interval.

## 8. Checking Networks, Mounts, and Filesystems

Containers often fail because live mounts or networks differ from operator assumptions.

### 8.1. Network Membership

~~~bash
docker inspect --format '{{json .NetworkSettings.Networks}}' api
docker network ls
docker network inspect app_backend
~~~

Record network name, driver, subnet, aliases, observed IPs, and co-located services. Container IPs change across recreations; never cite an old IP as proof for a new run.

If a service name fails to resolve, capture DNS lookups from the exact client container and network.

### 8.2. Mounts and Volumes

~~~bash
docker inspect --format '{{json .Mounts}}' api
docker volume inspect app-data
~~~

Record source, destination, type, read/write mode, and volume driver. For bind mounts, record filesystem/host paths carefully without exposing sensitive paths in inappropriate reports.

Mounts can hide pre-existing image contents. If binaries or configs disappear after mounting, document both the original image path and the live mount destination.

### 8.3. Permissions and Process Identity

Record effective UID/GID, owner/group/mode on target paths, supplementary groups, and user namespace mappings if relevant.

Never write simply `"permission denied"`. Record which process, operation, path, and file permissions existed at that moment.

### 8.4. Do Not Mutate Data to Test Before Backing Up

Never run recursive `chown`, delete files, alter permissions, or reattach production volumes just to see if errors vanish. Save metadata and assess data impact first. To verify, use snapshots or isolated copies.

## 9. Formulating Testable Hypotheses

A good hypothesis explains the symptom and yields observable predictions. It must be falsifiable through an experiment.

Template:

~~~text
Hypothesis:
Because of [specific cause], component [X] produces [symptom Y]
under [condition Z].

Supporting evidence:
- [Evidence 1]
- [Evidence 2]

Contradicting or missing evidence:
- [Evidence 3]
- [Uncollected info]

Prediction if true:
- [Observable result during reproduction]

Test:
- [Specific, controlled action]

Falsification criteria:
- [Result proving this hypothesis cannot explain the failure]
~~~

Example:

~~~text
Hypothesis H1:
API exits during startup because the database is not ready yet and the
app terminates after its first failed connection.

Supporting evidence:
- API log shows connection timeout at 10:01:14.
- Database health turns healthy at 10:01:32.
- API container exits with code 1 at 10:01:16.

Missing evidence:
- Whether API implements retries is unconfirmed.
- Not yet reproduced with identical image digest and config.

Prediction:
If the database starts slower than the API, the failure recurs.
If the database is healthy before API starts, the failure disappears.

Test:
In staging, start the database with a controlled delay while keeping
API image and config identical, collecting logs and timestamps.
~~~

### 9.1. Avoid Vague Hypotheses

"Docker is broken" names no mechanism and cannot be tested. Narrow it down:

- "The container cannot resolve hostname `database` on network `backend`."
- "The runtime image lacks the dynamic loader required by the binary."
- "UID `10001` lacks write permission on the volume mounted at `/var/lib/app`."
- "Memory cgroup hits `memory.max` during cache warmup."
- "Compose `command` override omits a mandatory argument."

Tie every hypothesis to a concrete prediction.

### 9.2. Ranking Hypotheses

Rank by:

- Fit with existing evidence.
- Frequency or architectural plausibility.
- Safety of testing.
- Cost and time to verify.
- Impact if true.

Avoid assigning artificial numeric scores when evidence is thin. Use clear tags like `"high priority"`, `"needs data"`, or `"unlikely"` with brief rationale.

### 9.3. Record Contradicting Evidence Too

If logs show the database turned healthy before the API started, the "API started too early" hypothesis weakens. If `memory.current` is low with zero memory events, revisit an OOM hypothesis (while still checking for host-level OOM or post-restart resets).

Actively seeking disconfirming evidence prevents confirmation bias.

## 10. Designing Incident Reproductions

Reproduction recreates conditions close enough to observe the symptom. The goal is not cloning all of production at any cost, but isolating suspect variables and testing predictions.

A reproduction record should state:

- Image digest and platform.
- Command, entrypoint, and arguments.
- Redacted environment/config version.
- UID/GID and filesystem permissions.
- Resource limits.
- Network topology and dependencies.
- Volume types, mount paths, and sample data.
- Docker/runtime/kernel versions if relevant.
- Input load, concurrency, and duration.
- Expected vs. actual results.

### 10.1. Minimal Reproduction

Start with the smallest setup retaining the suspect factor. If you suspect a bad command, you do not need the entire database and queue—just the image, entrypoint, arguments, and minimal environment.

If you suspect networking, keep the relevant network topology and DNS aliases. If you suspect memory limits, keep the limit and workload producing comparable peak memory.

### 10.2. Preserve the Baseline

Before testing, capture a baseline spec:

~~~text
Image digest: sha256:...
Command: /app/server --config /etc/app/config.yml
User: 10001:10001
Memory limit: 512 MiB
CPU quota: 1.5 cores
Network: app_frontend, app_backend
Mount: app-data -> /var/lib/app (rw)
Environment revision: config-2026-12-01.3
~~~

Never write secret values; record versions or authorized references.

### 10.3. Use Synthetic or Anonymized Data

Never copy sensitive production data onto laptops or unapproved debug environments. Construct synthetic datasets or scrubbed replicas matching key traits like size, distribution, or concurrency.

If real data is strictly necessary, follow organizational data-access, masking, retention, and deletion policies.

### 10.4. Stub Dependencies When Appropriate

You can use mocks or stubs to test client behavior, provided differences from real dependencies are documented. Stubs verify timeouts, retries, and response parsing; they do not prove a production database or network behaves identically.

When real interaction matters, reproduce in staging or an isolated environment running matching dependency versions and configs.

## 11. Testing One Variable at a Time

Starting from your baseline, alter one factor deliberately. Changing memory limit, image, command, and timeout simultaneously makes it impossible to tell which change resolved the error.

Example experiment log:

| Trial | Single Variable Changed | Observed Result | Tentative Conclusion |
|---|---|---|---|
| T0 | Baseline | Error reproduces 3/3 runs | Stable reproduction |
| T1 | Raised memory limit only | Error disappears 3/3 runs | Supports memory pressure; confirm with metrics |
| T2 | Restored memory limit, disabled cache warmup only | Error disappears 3/3 runs | Warmup peak memory may be the trigger |
| T3 | Kept old warmup, raised limit | Error disappears | Further tests needed to separate interaction |

Illustrative only. Seeing "no more errors" does not prove causality until relevant metrics are inspected and random variance is ruled out.

### 11.1. Define Success Criteria Before Testing

Examples:

- Container stays `Running` for at least 15 minutes.
- Health check turns `healthy` within 60 seconds.
- Zero new restarts.
- p95 latency stays below the service SLO.
- Zero OOMs or sustained throttling.
- Sample requests succeed.
- Zero data loss or duplicate writes.

Criteria must fit the workload. For a one-shot job, `Exited (0)` is success—never expect `Running` for every container type.

### 11.2. Repeat Experiments

A single clean run may reflect lucky timing. For intermittent bugs, repeat enough trials under steady conditions, recording both failures and passes.

Never omit "inconvenient" runs from reports. Reproduction frequency is vital evidence.

### 11.3. Avoid Concurrent Edits by Multiple People

If multiple operators deploy or tweak settings during an investigation, the baseline shifts uncontrollably. Assign a clear environment owner and lock or coordinate changes.

In production, coordinate changes through the incident commander or service owner. Never run disruptive tests or random limit edits on live traffic.

## 12. Investigation Example: Container OOM During Startup

Suppose an API restarts while warming caches after a deploy.

### 12.1. Initial Observations

~~~text
Service: catalog-api
Container: catalog-api-2
Image: registry.example.com/catalog/api:2.8.1
Symptom: container restarts during startup phase
Exit code: 137
OOMKilled: true
Memory limit: 512 MiB
Time window: 09:15-09:17 UTC+7
~~~

This confirms Docker recorded an OOM event, though it does not yet identify which component consumed the memory.

### 12.2. Hypotheses

~~~text
H1: Startup cache warmup creates a memory peak exceeding 512 MiB.

Predictions:
- memory.events oom_kill increments during warmup.
- Memory usage climbs steeply before container dies.
- Disabling warmup in staging reduces peak memory and prevents OOM.

H2: Host ran out of memory due to sibling workloads.

Predictions:
- Host memory pressure rises at the same time.
- Host-level OOM events may appear.
- Other containers on the same host show impact.
~~~

### 12.3. Evidence to Collect

- `docker inspect`: `OOMKilled`, exit code, restart count, memory limit.
- Time-series container and host memory metrics.
- Cgroup `memory.current`, `memory.max`, and `memory.events` if still present.
- Startup logs and warmup start timestamp.
- Sibling workloads on the same host.
- Pre/post-deploy image digests and config revisions.

If the container restarted, old cgroup counters may be gone; pull historical data from monitoring or host logs.

### 12.4. Reproduction

In staging:

1. Use the exact image digest.
2. Apply the exact memory limit.
3. Load a synthetic dataset of comparable size.
4. Run warmup at matching concurrency.
5. Capture memory metrics and logs.
6. Repeat baseline runs to confirm the failure.
7. Test toggling warmup or shrinking batch size as a single isolated variable.

### 12.5. Evaluation

If the baseline reproduces OOM and altering only warmup drops peak memory sharply, `H1` is supported. If raising the memory limit hides the crash without memory telemetry, you still cannot tell whether the app legitimately needs more RAM or has an unbounded leak/cache.

State confidence levels and remaining gaps, then propose controlled changes with monitoring criteria.

## 13. Investigation Example: API Exits Because Dependency Is Unready

Suppose an API starts alongside a database via Compose and occasionally exits with code `1`.

### 13.1. Initial Evidence

~~~text
10:00:01 API container started
10:00:02 API log: connection timeout to database:5432
10:00:03 API process exited with code 1
10:00:18 Database health status became healthy
~~~

This fits an early-connection hypothesis, yet you still must verify DNS, port, credentials, and database acceptance.

### 13.2. Testable Hypothesis

~~~text
H1: API does not retry when database is unready.

Predictions:
- When database starts slowly, API exits after first connect attempt.
- When database is healthy before API starts, API runs cleanly.
- Keeping startup order while adding bounded retries lets API survive startup delay.
~~~

### 13.3. Reproduction

- Keep exact Compose config and image digest.
- Start database with a controlled recovery delay.
- Collect database health, API logs, and Docker events.
- Run unchanged baseline.
- Test Compose health condition alone.
- Test application retry policy alone.
- Compare startup success counts, time-to-ready, and error rates.

### 13.4. Bounded Conclusion

If the health condition fixes startup in tests yet the API still crashes when the database restarts later, the app needs runtime retry/reconnect logic. `depends_on` does not keep dependencies ready across the entire container lifecycle.

## 14. Investigation Example: Failure After Switching Base Image

Suppose a runtime image switched from Debian slim to Alpine to save space. Builds pass, yet the container exits with a dynamic library error.

### 14.1. Hypothesis

The binary or native dependency was compiled for `glibc`, whereas Alpine uses `musl` libc; the runtime lacks the required dynamic loader or ABI.

### 14.2. Evidence

- Pre/post image digests.
- Base image tags/digests and architectures.
- Logs containing loader/library errors.
- Binary's ELF interpreter.
- Required shared libraries list.
- Test results on old vs. new runtime images.

### 14.3. Reproduction

Keep source, command, environment, and workload constant; swap only the base image to compare. Inspect ELF binaries with `readelf` in a build/debug stage—no compiler is needed inside the runtime image.

If reverting to a compatible base image makes the container run, the hypothesis is supported. If it still fails, check artifact integrity, architecture, and other dependencies.

## 15. Managing Evidence and Traceability

Evidence must let peers verify findings without leaking sensitive data into inappropriate locations.

Every evidence item should include:

- ID or filename.
- Collection source.
- Collection timestamp.
- Relevant container ID / image digest.
- Covered time window.
- Collector person or system.
- Sensitivity level and access controls.
- Notes on redaction or transformation.
- File hash when integrity verification matters.

Example:

| Evidence ID | Source | Contents | Time Window | Notes |
|---|---|---|---|---|
| E-01 | `docker inspect` | `State`, `ExitCode`, `OOMKilled`, image ID | 09:17 | Environment stripped |
| E-02 | Application logs | Startup and connection errors | 09:14-09:18 | Tokens masked |
| E-03 | Metrics store | Memory usage and limits | 09:10-09:20 | 15s interval |
| E-04 | Deployment record | Image digest and config revision | 09:00 | Read-only export |

Never write `"checked logs"` without stating which logs, what time window, and where they are stored. If evidence cannot be saved, note why and who can retrieve it.

### 15.1. Keeping Originals Separate from Redacted Copies

When authorized to store raw logs, enforce strict access controls and share redacted copies. Never mutate original evidence; document which fields were masked or normalized.

### 15.2. Verifying Integrity When Needed

For critical evidence files, record a SHA-256 hash:

~~~bash
sha256sum incident-api-logs.txt
~~~

Hashing proves a file was not altered after collection, though you still must record collection source and timestamp.

## 16. Incident Record Template

Use this template in tickets or internal docs. Fill verified facts and explicitly flag missing items.

~~~text
INCIDENT ID:
Title:
Recorded by:
Incident owner:
Status:
Impact level:

1. SUMMARY
- Service/workload:
- Environment/cluster/host:
- Symptom:
- Affected users/features:
- Start time:
- Detection time:
- Recovery time:

2. RUNTIME IDENTITY
- Container name:
- Container ID:
- Image reference:
- Image digest:
- Platform/architecture:
- Docker/Compose/runtime version:
- Source revision:
- Config revision:

3. STATE AND COMMAND
- Container state:
- Exit code:
- OOMKilled:
- Restart count:
- Path/Args:
- Entrypoint/Cmd:
- Working directory:
- User UID/GID:
- Restart policy:

4. RELEVANT CONFIGURATION
- CPU/memory/PIDs limits:
- Environment variable presence (no secrets):
- Network/mode/aliases:
- Mounts/volumes:
- Read-only/capabilities/security options:
- Dependencies and health status:

5. TIMELINE
- Timestamp:
- Source:
- Event/observation:

6. EVIDENCE
- Evidence ID:
- Source:
- Time range:
- File/link:
- Redaction/integrity note:

7. HYPOTHESES
- H1:
- Evidence supporting H1:
- Evidence against H1:
- Prediction if H1 is true:
- Test and falsification criteria:
- Confidence:
- Owner:

8. REPRODUCTION
- Environment:
- Image digest:
- Config baseline:
- Input/data:
- Steps:
- Expected result:
- Actual result:
- Reproduction frequency:

9. EXPERIMENTS AND CHANGES
- Trial ID:
- Single variable changed:
- Before:
- After:
- Result:
- Rollback:
- Approval/change reference:

10. CONCLUSION
- Root cause / most likely cause:
- Evidence:
- Remaining uncertainty:
- Corrective action:
- Preventive action:
- Follow-up owner:
- Review date:
~~~

This template can be trimmed for minor issues, yet never drop essential fields like image identity, timestamps, evidence, hypotheses, and reproduction results if they affect verifiability.

## 17. Hypothesis and Experiment Log Templates

Incidents often involve competing hypotheses. Track each hypothesis's status in a dedicated table:

| ID | Hypothesis | Key Evidence | Contradicting Evidence | Test | Status |
|---|---|---|---|---|---|
| H1 | Memory limit too low | `OOMKilled`, memory events | Missing memory time series | Reproduce startup at same limit | Testing |
| H2 | Database not ready | Connect timeout before healthy | Retries not yet tested | Delay database startup | Not tested |
| H3 | Binary missing shared library | Loader error in logs | ELF not yet analyzed | Check runtime dependencies | High priority |

Possible statuses:

- Newly logged.
- Awaiting evidence.
- Testing.
- Supported.
- Refuted.
- Inconclusive.

Never delete refuted hypotheses. Record why they were ruled out so teammates do not repeat the same dead-end path without new evidence.

### 17.1. Recording Per-Trial Results

| Trial | Baseline | Single Change | Runs | Result | Conclusion |
|---|---|---|---:|---|---|
| T0 | Config A | None | 3 | Failed 3/3 | Reproducible |
| T1 | Config A | Memory limit 512 -> 768 MiB | 3 | Passed | Related, not yet conclusive |
| T2 | Config A | Reduced batch size | 3 | Passed | Compare peak memory |
| T3 | Config A | Swapped base image | 3 | Loader error | Found incompatible dependency |

Record exact command, image digest, config revision, and timestamp per trial. If two variables had to change together, state why and do not claim single-variable isolation.

## 18. Rules for Changing Configuration After Gathering Evidence

Once you have a top hypothesis and reproduction, write a change plan:

1. Goal of the change and hypothesis being verified.
2. Specific parameter or config file.
3. Current value and proposed value.
4. Scope of affected workloads.
5. Impact on resources, security, and data.
6. Success criteria.
7. Rollback procedure.
8. Owner and change window.
9. Metrics/logs to monitor post-deploy.

### 18.1. Change One Variable per Experiment

If you suspect CPU quota, change only CPU quota in the first test while holding image, memory, command, and workload constant. If you suspect the image, hold runtime config constant and swap only the image digest deliberately.

When a real change forces coupled adjustments, document those coupled factors and bound your conclusions accordingly.

### 18.2. Record Before/After Metrics

Example:

~~~text
Parameter: memory limit
Before: 512 MiB
After: 768 MiB
Image digest: unchanged
Config revision: unchanged
Workload: same dataset and concurrency
Results:
- Peak memory: 498 MiB -> 612 MiB
- OOM events: 2 -> 0 across 5 runs
- p95 startup: 42 s -> 44 s
Conclusion:
Results support the hypothesis that the memory limit was insufficient for
this workload. Monitor production and check long-term memory trends.
~~~

Illustrative figures only. In real incidents, use measured numbers and clear units.

### 18.3. Verifiable Rollback

A rollback must restore a known image/config revision. Document:

- Previous version.
- Restoration steps.
- Rollback triggers.
- Whether any data underwent irreversible changes.
- Post-rollback verification checks.

Never write simply `"rollback if broken"`. Name the operator, exact command/procedure, and criteria confirming stability returned.

## 19. Actions That Can Destroy Evidence

Consider what evidence you still need before running:

- `docker rm` or `docker compose down` removes container metadata and inspectable objects.
- `docker compose up` with a new image/config replaces the failing instance.
- Restarting resets process state and certain cgroup counters.
- Deleting or recreating volumes destroys investigative data.
- `chown`/`chmod` alters original permission metadata.
- Deleting or manually rotating logs breaks timelines.
- Rebuilding over the same tag moves the tag away from the failing artifact.
- Rotating a secret prevents reproducing the initial credential state.

During urgent service recovery, availability may take precedence per incident policy. Even then, capture minimal evidence beforehand if feasible and document which data could not be collected due to emergency recovery.

## 20. Protecting Sensitive Data in Incident Records

Incident records can contain internal topology, IP addresses, hostnames, mount paths, tokens, or user data. Collect only what is necessary and store it in access-controlled systems.

Never paste into general tickets:

- Passwords, API tokens, private keys.
- Full environments containing secrets.
- Secret mount file contents.
- Connection strings with credentials.
- Personal data or user payloads unrelated to diagnosis.
- Unapproved production volume snapshots.

Record secret references, versions, or presence instead of plaintext values:

~~~text
DATABASE_PASSWORD: injected=true
Secret reference: catalog-db-credentials
Secret version: v17
Secret value: [REDACTED]
~~~

To compare two secret versions, use metadata or authorized verification workflows. Never put weak hashes of secrets into public tickets, as hashes can assist guessing.

## 21. Sharing Records for Seamless Handoffs

A record succeeds when the incoming engineer does not need to re-ask basic questions.

Before handoff, verify:

- Title states the concrete symptom.
- Scope and impact are defined.
- Timeline includes timezone and sources.
- Container ID and image digest are recorded.
- Logs/metrics include links or evidence IDs.
- Hypotheses include predictions and falsification criteria.
- Reproduction steps are explicit.
- Trial results are logged.
- Current state and open questions are clear.
- Owner and next step are assigned.

Handoff example:

~~~text
Confirmed:
- API container exited with code 1.
- Logs show database connection timeout.
- Database turned healthy ~16 seconds after API started.

Top hypothesis:
- API does not retry when dependency is unready.

Reproduced:
- 3/3 times with 20s database startup delay.
- 0/3 times when database is healthy before API starts.

Not yet tested:
- Application-level retry/backoff.
- Database restart after API is already healthy.

Next step:
- Test retry behavior in staging using the exact same image digest.
Owner: platform-on-call
~~~

Handoffs must clarify whether current conclusions are tentative or confirmed.

## 22. Hands-On Lab: Writing a Container Incident Record

This lab simulates a container exiting due to an invalid command, recording evidence, hypotheses, and reproduction steps before fixing it.

### 22.1. Create a Failing Baseline

~~~bash
docker run --name incident-lab alpine:3.20 bash -c 'echo service started'
~~~

Alpine omits `bash` by default, so the container exits with command not found.

Keep the container for inspection; do not use `--rm`.

### 22.2. Collect Evidence

~~~bash
docker ps -a --no-trunc --filter name=incident-lab
docker inspect --format 'Status={{.State.Status}} Exit={{.State.ExitCode}} Error={{.State.Error}} Image={{.Image}}' incident-lab
docker logs --timestamps incident-lab
docker image inspect alpine:3.20
~~~

Record timestamps, image ID/digest where available, executed command, exit code, and `stderr` message. Note that tag `alpine:3.20` can change over time; in a lab, pull once and record the exact image ID used.

### 22.3. Write a Hypothesis

~~~text
H1:
The container exited because the bash command does not exist in the image.

Evidence:
- Logs report executable bash not found.
- Image is an Alpine base without bash installed.

Prediction:
- /bin/sh exists and works.
- Changing the command to /bin/sh succeeds.

Test:
- Keep image and everything else constant; replace only executable bash with /bin/sh.
~~~

### 22.4. Reproduce with One Change

~~~bash
docker run --name incident-lab-fixed alpine:3.20 /bin/sh -c 'echo service started'
~~~

The new container exits with code `0` after `echo` finishes. In this lab, that is the expected outcome of the check command. For a long-running service, run an appropriate foreground server process instead.

### 22.5. Compare and Conclude

Record:

- Baseline failed with `bash`.
- Evidence from `logs` and `inspect`.
- Experiment changing only the executable.
- Result with `/bin/sh`.
- Limitation: lab only verified the shell command, not real application startup.

### 22.6. Clean Up the Lab

~~~bash
docker rm incident-lab incident-lab-fixed
~~~

Remove only the two lab containers created. Never delete other containers or volumes on the host.

## 23. Common Investigation Mistakes

**Fixing before reading logs.** Original state may be lost or overwritten. Gather at least `inspect`, `logs`, image identity, and timeline first whenever possible.

**Calling speculation a root cause.** Metric correlation does not prove causation. Formulate hypotheses and testable predictions.

**Recording only the image tag.** Tags move. Record image ID/digest and platform.

**Writing only "container restarted".** Record container ID, exit code, `OOMKilled`, restart count, and timestamps.

**Omitting effective configuration.** Compose or runtime flags can override Dockerfiles. Record `Path`/`Args`, user, mounts, limits, and active settings.

**Changing multiple variables at once.** Results cannot be attributed to one cause. Design single-variable tests and note exceptions.

**Reproducing in a wildly different environment.** Tests dropping the exact image, resource limits, or key dependencies may not reflect production. Note all differences.

**Using production data recklessly.** Risks leaking secrets or corrupting state. Use synthetic/anonymized datasets in isolated environments.

**Recording only passing runs.** Failures and reproduction rates are vital evidence. Log every trial.

**Skipping falsification criteria.** Hypotheses turn into untestable claims. Define what result would weaken or refute the hypothesis.

**Failing to snapshot pre-change state.** Prevents rollback and comparison. Save baseline and revisions first.

**Sharing raw output containing secrets.** Review and redact before posting to tickets or handoffs.

## 24. Checklist Before Changing Configuration

- [ ] Defined incident scope, impact, and timestamps.
- [ ] Recorded container ID, image ID/digest, platform, and host/node.
- [ ] Saved `State`, `ExitCode`, `OOMKilled`, `RestartCount`, and timestamps.
- [ ] Collected logs and Docker events over the relevant window.
- [ ] Recorded effective command, `Path`, `Args`, `Entrypoint`, `Cmd`, and `WorkingDir`.
- [ ] Recorded UID/GID, resource limits, networks, and mounts.
- [ ] Saved config revisions and deployment timeline.
- [ ] Separated observations from interpretations.
- [ ] Backed each hypothesis with supporting and contradicting evidence.
- [ ] Gave each hypothesis predictions and falsification criteria.
- [ ] Defined a safe reproduction method and input dataset.
- [ ] Saved baseline for comparison.
- [ ] Isolated a single variable to change per experiment.
- [ ] Defined success criteria and trial counts.
- [ ] Documented rollback procedure and owner.
- [ ] Redacted secrets and sensitive data from evidence.
- [ ] Noted uncollected information and why.
- [ ] Prepared timeline and handoff so peers can continue seamlessly.

## 25. Conclusion

Recording hypotheses, evidence, and reproduction steps before modifying configuration makes troubleshooting verifiable and handoff-ready. Start by identifying the exact workload, container ID, image digest, state, logs, events, metrics, and effective configuration. Separate observed events from inferences, write hypotheses with concrete predictions and falsification criteria, and build a baseline faithful to the failing conditions.

In reproduction environments, change one variable intentionally, repeat trials, and log both successes and failures. Before touching production, define scope, success criteria, and rollback; protect secrets and data; and preserve forensic state before restarting, recreating, or modifying volumes. Strong records clarify why a change was made, which evidence backed it, and how recovery was confirmed.
