# Rolling Updates, Pause Conditions, and Service Rollback

## Learning objectives

After completing this lesson, you will be able to:

- Describe how the **Docker Swarm manager** maintains a service's desired state via **tasks** and why changing image/config triggers task replacement.
- Design rolling updates using `update-parallelism`, `update-delay`, `update-order`, `update-monitor`, `update-max-failure-ratio`, and `update-failure-action`.
- Distinguish **pausing an update (`pause`)**, **continuing despite failures (`continue`)**, and **automatically reverting to the previous config (`rollback`)**.
- Read and configure a dedicated **rollback policy**: `rollback-parallelism`, `rollback-delay`, `rollback-order`, `rollback-monitor`, `rollback-max-failure-ratio`, and `rollback-failure-action`.
- Use `docker service inspect`, `docker service ps --no-trunc`, `docker service ls`, `docker service logs`, and `docker service rollback` to diagnose version transitions.
- Understand why a task in `RUNNING` state or a passing health check **does not automatically guarantee the application is ready for requests**.
- Choose `start-first` vs. `stop-first` based on concurrency, resources, ports, stateful workloads, and graceful shutdown.
- Configure `deploy.update_config` / `deploy.rollback_config` for Swarm stacks and distinguish `docker stack deploy` from `docker compose up`.
- Practice a clean update, intentionally inject **a controlled task failure**, observe auto-rollback, and restore the lab environment.
- State rollback boundaries: Swarm reverts to the **previous service specification**, not databases, schemas, volume files, or externally changed secrets.
- Build a production rollout/rollback runbook incorporating observability, stop thresholds, data compatibility, and approvals.

## 1. Scenario: shipping a new release without replacing everything at once

A web service has 6 replicas. The team needs to roll out a new image version, yet a configuration bug could make containers start and immediately exit. Replacing all 6 replicas simultaneously risks a complete outage.

A **rolling update** replaces service tasks in batches, optionally adding delays and automated reactions when failing tasks are detected.

~~~text
Before update:
  Service api: V1 V1 V1 V1 V1 V1

Batch 1 (parallelism = 2):
  Service api: V2 V2 V1 V1 V1 V1

Batch 2:
  Service api: V2 V2 V2 V2 V1 V1

Batch 3:
  Service api: V2 V2 V2 V2 V2 V2
~~~

This is a logical diagram, not showing exact node placement order. If a batch fails, Swarm decides to **pause/continue/rollback** per policy; live state mid-rollout can hold a **mix of old and new versions**.

**Rolling updates limit blast radius; they do not automatically provide zero downtime, safe database migrations, or application SLO evaluation.**

## 2. Service, task, container: three levels to keep distinct

~~~mermaid
flowchart TD
    M["Swarm manager<br/>Desired state: service replicas=3"] --> S["Service spec<br/>image, env, mounts, update policy"]
    S --> T1["Task slot 1"]
    S --> T2["Task slot 2"]
    S --> T3["Task slot 3"]
    T1 --> C1["Container A on Node X"]
    T2 --> C2["Container B on Node Y"]
    T3 --> C3["Container C on Node Z"]
    S --> U["Update/rollback controller<br/>reconcile desired spec"]
    U -.-> T1
    U -.-> T2
    U -.-> T3
~~~

**Service** declares desired state: image, command, env, replicas, networking, resource constraints, mounts, and policies.

**Task** is a unit of work scheduled by Swarm for a service. A terminal task is never “revived” by swapping the image inside the old container; Swarm spawns a **new task** matching the desired state.

**Container** is the runtime process implementing a task on a node. A service update can cause one replica slot to be backed by multiple distinct task IDs **at different points in time**.

Therefore, never describe an update as “Docker swapping files inside a running container.” It is **replacing containers/tasks** with new instances from the updated service specification.

## 3. Rolling updates vs. `docker run` and `docker compose up`

| Tool | Managed object | Swarm update/rollback policies? |
| --- | --- | --- |
| `docker run` | One container on a daemon. | No; operator handles recreation/rollback manually. |
| `docker compose up` | Compose app on target Docker Engine. | Not the Swarm scheduler; `deploy.update_config` does not carry Swarm execution semantics in local Compose. |
| `docker service update` | One Swarm service. | Yes; Swarm manager executes `UpdateConfig` and `RollbackConfig`. |
| `docker stack deploy` | Multiple Swarm services/stacks. | Yes, per service specs accepted by Swarm within supported format limits. |

**Common trap:** Adding `deploy.update_config.parallelism: 1` to a Compose file and running `docker compose up -d` **does not mean** you are running Swarm rolling updates. Know **which orchestrator is running** and where task state lives.

## 4. When does an update start?

Changing a service specification field that **affects container tasks**—such as image, command, environment, mounts, or secret/config references—typically causes Swarm to replace tasks per update policy.

Example:

~~~bash
docker service update \
  --image registry.example.org/team/api:2.0 \
  my_api
~~~

Hostname and image above are **placeholders**; do not run verbatim. In production, use built/pushed images or digests and verify nodes can pull them.

Actions that may **not replace tasks automatically**:

- Changing only `--update-parallelism` or policy metadata.
- Updating service settings that leave the task template untouched.

To force a **rolling restart even when the task template hasn't changed**:

~~~bash
docker service update \
  --force \
  --update-parallelism 1 \
  --update-delay 10s \
  my_api
~~~

**Warning:** `--force` genuinely replaces tasks and can disrupt applications. Never run it in production “just to see if it helps.”

## 5. `stop-first` vs. `start-first`: in what order are tasks replaced?

Updating a replica slot involves an **old task** and a **new task**. The `order` setting decides whether they overlap.

### `stop-first`

~~~text
slot N:  [V1 running] ─ stop ─ [gap / scheduling] ─ [V2 starting] ─ [V2 running]
~~~

Swarm stops the old task before starting the new task. This is the common default in Docker service updates.

**Pros:** Avoids running two instances per slot simultaneously; fits exclusive resources/ports or workloads prohibiting dual writers.

**Trade-off:** Temporarily reduces active replica capacity mid-update; single-replica services experience downtime.

### `start-first`

~~~text
slot N:  [V1 running ────────────── stop]
                  [V2 starting ─ V2 running ─────]
~~~

Swarm starts the new task **before stopping the old task**. This can reduce serving gaps when startup is fast and spare resources exist.

**Does not guarantee zero downtime**, because:

- A `RUNNING` process might not have bound its port or warmed up yet.
- Both versions handle requests/events simultaneously.
- Fixed host-mode published ports, GPUs, local locks, exclusive volume writers, or placement constraints may make overlap **impossible**.
- Swarm/ingress/load balancers may still route to a stopping task or unready new task without proper routing and healthcheck design.

### Selection guidelines

| Workload | Preferred direction | Conditions |
| --- | --- | --- |
| Stateless HTTP with multiple replicas | Can use `start-first`. | Spare headroom, readiness/health design, graceful drain. |
| Single-replica HTTP | `start-first` can reduce downtime. | No host-port conflict and sufficient resources. |
| Queue-consuming worker | Depends on queue/ack/idempotency. | Two versions run concurrently; avoid duplicate side effects. |
| Singleton scheduler/cron | Usually `stop-first` or leader election. | Prevent two overlapping job runs. |
| Exclusive-writer database | Never treat Swarm `start-first` as DB failover. | Use dedicated HA/migration/backup tooling. |

## 6. `update-parallelism`: how many tasks change per batch?

~~~bash
docker service update --update-parallelism 2 my_api
~~~

For a 10-replica service, parallelism 2 allows **at most 2 tasks updated concurrently** by the update controller. Once conditions clear, the controller proceeds to the next batch.

| Value | Practical meaning | Risk |
| --- | --- | --- |
| `1` | Replace one task at a time. | Slower, but minimal blast radius per batch. |
| `2`/`3` | Replace a small group. | Requires proportional headroom. |
| `0` | Update all tasks simultaneously. | Total outage if the new version fails. |

**Do not assume 10 replicas × parallelism 2 finishes in exactly 5 × startup time.** The scheduler waits on task placement, node resources, image pulls, update monitoring, and network constraints.

### Capacity math

If a service has 8 replicas and updates with `start-first` and parallelism 2, the cluster may temporarily need capacity for **around 10 instances at once** due to overlap. Factor this headroom into CPU/memory reservations.

### `global` and `replicated`

`replicated` sets a fixed replica count; `global` runs one task per eligible node. Update policies remain service-level behavior, though task count follows node/placement eligibility. `replicated-job` and `global-job` are **job modes** that do not support rolling update/rollback policies like long-running services.

## 7. `update-delay`: spacing between task batches

~~~bash
docker service update \
  --update-parallelism 2 \
  --update-delay 10s \
  my_api
~~~

Delay helps:

- Smooth out image pull spikes and container restarts.
- Give metrics and logs time to surface errors after each batch.
- Limit how quickly traffic shifts onto the new version.

However, `delay` is **not** a readiness gate and does not check business SLOs. If an app breaks after 3 minutes while delay is 10 seconds, the rollout may replace many tasks before external canary monitors notice.

**Best practice:** pair delay with `update-monitor`, healthchecks, synthetic traffic/SLO monitoring, and operator rollout gates.

## 8. `update-monitor`: window to detect failing tasks

~~~bash
docker service update \
  --update-monitor 30s \
  my_api
~~~

Swarm watches each updated task during the monitor duration to judge rollout failures under the update policy. A task that **fails to start** or **exits abnormally within the monitor window** counts as an update failure.

### Example

~~~text
T0:         V2 task created
T0 + 2s:    process RUNNING
T0 + 5s:    process exit 1
monitor:    30s
Result:     task failure recorded inside update window
~~~

If a process crashes **after** the monitor window expires, Swarm may still restart/reschedule per restart policy, but that crash won't necessarily trigger the rollout's **update failure action**.

### Note on defaults

Different Docker Docs pages/CLI references state **different default monitor values**. Never build exercises or SLOs around an assumed default “5s or 30s.” **In real releases, set `--update-monitor` explicitly and verify `docker service inspect .Spec.UpdateConfig.Monitor`** on your target Engine version.

**Limitation:** Monitor is not an HTTP readiness test; implement application-level healthchecks and traffic probes.

## 9. `update-max-failure-ratio`: tolerated failure threshold

Value lies in **[0, 1]**, expressing the tolerated failure fraction during an update.

~~~bash
docker service update \
  --update-max-failure-ratio 0 \
  my_api
~~~

| Value | Practical meaning |
| --- | --- |
| `0` | Zero tolerated update task failures as counted by the controller. |
| `0.1` | Roughly 10% failure tolerance in update accounting; not “exactly one task” per batch. |
| `1` | Very permissive of failures; rarely safe when rollouts must halt on errors. |

### Conceptual example

On a 10-replica service, a `0.1` failure ratio permits a bounded failure share before marking the overall update failed. Accounting ties to **updated tasks and live states**, so do not assume you can predict per-batch thresholds purely by dividing replica count.

**Suggested policy for sensitive workloads:** start at `0` with low parallelism, adjusting only with evidence from canarying, metrics, and capacity tests.

## 10. `update-failure-action`: `continue`, `pause`, or `rollback`?

~~~bash
docker service update \
  --update-failure-action rollback \
  my_api
~~~

| Value | Behavior when failures exceed threshold | Practical use |
| --- | --- | --- |
| `pause` | Halts rollout, leaving a possible mix of old/new tasks. | Want SREs to inspect before changing further. |
| `continue` | Keeps updating remaining tasks anyway. | Only when per-task failures are explicitly tolerable; risky for availability. |
| `rollback` | Automatically initiates rollback to the **previous service specification** per rollback policy. | Shortens exposure to broken builds when failure signals are trustworthy. |

### `pause` does not mean “system reverted to old version”

When an update pauses, tasks already updated cleanly **remain on the new version**, while untouched tasks remain on the old version. To restore uniformity, decide whether to **resume the update** or **roll back** per runbook.

### `continue` is not infinite retry

`continue` lets the update controller advance despite recorded failures; task restart policies remain separate. If the entire new version is broken, continuing widens the outage.

### Auto-rollback can also fail

If the old image cannot be pulled, secrets were deleted, nodes ran out of resources, or DB schemas changed incompatibly, the previous version **cannot recover via spec rollback alone**.

## 11. Complete CLI update policy example

Sample policy for a replicated service:

~~~bash
docker service update \
  --update-parallelism 1 \
  --update-delay 10s \
  --update-order start-first \
  --update-monitor 45s \
  --update-max-failure-ratio 0 \
  --update-failure-action rollback \
  my_api
~~~

**Example command**, do not run on production: `my_api` is a placeholder, `start-first` requires checking resource/port/stateful conflicts, and setting policy flags alone may not replace tasks until a template field changes.

An image update step can follow separately once the policy is reviewed:

~~~bash
docker service update \
  --image registry.example.org/team/api@sha256:ACTUAL_DIGEST \
  my_api
~~~

`ACTUAL_DIGEST` must be a real verified digest; never run placeholders. To confirm rollout settings are locked in before deploying an image, **run `docker service inspect` right before changing the image**.

## 12. Rollback policy is configured separately from update policy

When instructed to revert to the previous spec, Swarm follows **rollback config**, rather than simply “reversing update config.”

~~~bash
docker service update \
  --rollback-parallelism 1 \
  --rollback-delay 5s \
  --rollback-order stop-first \
  --rollback-monitor 30s \
  --rollback-max-failure-ratio 0 \
  --rollback-failure-action pause \
  my_api
~~~

| Parameter | Meaning |
| --- | --- |
| `rollback-parallelism` | Max tasks rolled back concurrently; `0` can revert all at once. |
| `rollback-delay` | Interval between rollback batches. |
| `rollback-order` | `stop-first` or `start-first` when reverting to old spec. |
| `rollback-monitor` | Window watching each rolled-back task for failures. |
| `rollback-max-failure-ratio` | Failure ratio tolerated during rollback. |
| `rollback-failure-action` | `pause` or `continue` if rollback exceeds threshold; **no nested `rollback` option**. |

**Do not assume rollback must always be maximally fast:** if reverting to the old version causes state contention or capacity shortages, `parallelism=0` can worsen things. Assess recovery risk just like forward rollouts.

## 13. Manual rollback: which commands are supported?

Two forms appear in Docker CLI docs:

~~~bash
# Explicit syntax:
docker service rollback my_api

# Alternative syntax:
docker service update --rollback my_api
~~~

Both require a **Swarm manager node** and revert to the service configuration prior to the last applicable update.

### Never mix `--rollback` with other service-update flags in one command

Older docs show examples combining `--rollback` with update flags. Newer Swarm service docs warn against combining `--rollback` with other flags. **The clearest practice is running `docker service rollback SERVICE` or `docker service update --rollback SERVICE` standalone**, having configured rollback policies ahead of time.

### Rollback is not “revert to any arbitrary commit”

Swarm stores the immediate previous service spec for rollback—not a multi-version release archive. To revert to an older release several deploys back, pull its **recorded artifact digest/config** and execute a verified deployment.

## 14. `UpdateStatus`, desired state, and decision signals

~~~bash
docker service inspect --pretty my_api
docker service inspect --format '{{json .UpdateStatus}}' my_api
docker service inspect --format '{{json .Spec.UpdateConfig}}' my_api
docker service inspect --format '{{json .Spec.RollbackConfig}}' my_api
~~~

Sample output:

~~~json
{
  "State": "paused",
  "StartedAt": "2026-11-30T01:00:00Z",
  "Message": "update paused due to failure or early termination of task ..."
}
~~~

This JSON is **illustrative**; real timestamps/messages depend on Engine version and rollout details. Common states include `updating`, `paused`, `completed`, `rollback_started`, `rollback_paused`, and `rollback_completed`.

**Inspect together:**

- `.Spec`: current desired service configuration.
- `.PreviousSpec` (when present): previous service config used for rollback.
- `.UpdateStatus`: latest update/rollback state and message.
- `docker service ps`: **actual tasks** `RUNNING/FAILED/REJECTED` across nodes.
- `docker service ls`: running vs. desired replicas, e.g. `2/3`.

Never conclude “rollback restored service” solely because `UpdateStatus=rollback_completed`. Verify health, traffic, business metrics, and consistent image/command/env across new replicas.

## 15. `docker service ps --no-trunc`: observing task history

~~~bash
docker service ps my_api
docker service ps --no-trunc my_api
~~~

Healthy slot output might look like:

~~~text
api.1          my-image:v2   nodeA   Running    Running 12s
 \_ api.1      my-image:v1   nodeA   Shutdown   Shutdown 20s
~~~

Failed update example:

~~~text
api.2          my-image:v1   nodeB   Running    Running 40s
 \_ api.2      my-image:v2   nodeB   Shutdown   Failed 15s  "task: non-zero exit ..."
~~~

These outputs are **illustrative**; exact ordering/formatting may vary. `--no-trunc` reveals full task IDs, resolved image digests (where present), and complete error messages.

### Task history is bounded

Swarm managers keep a finite number of historical tasks controlled by `task-history-limit`. Older tasks drop out of `docker service ps`. Therefore:

- Send release events, deployment IDs, and task/error logs to centralized observability.
- Never treat the absence of old tasks in `service ps` as proof “no error ever happened.”
- Never raise production retention/history limits blindly without sizing manager resources.

## 16. Service-level logs and log drivers

~~~bash
docker service logs --tail 50 --timestamps my_api
docker service logs --tail 30 --follow my_api
~~~

Per Docker Docs, `docker service logs` works for services using **`json-file` or `journald`**. Do not expect full output if the service uses `local` or another remote logging driver.

When `service logs` is unsupported:

1. Check the service/container logging driver.
2. Query the corresponding log collector or authorized node-level logs.
3. Run `docker service ps --no-trunc` for exit reasons/states.
4. Inspect container logs on the **node hosting the task** if still present and supported.

**Never print secrets into logs** or show raw `docker service inspect` on public screens/CI logs; specs can expose env vars, labels, and sensitive operational details.

## 17. Healthcheck and readiness: what does Swarm actually see?

Image `HEALTHCHECK` or service `--health-cmd` tests a process/container health signal:

~~~dockerfile
HEALTHCHECK --interval=10s --timeout=2s --retries=3 \
  CMD wget -qO- http://127.0.0.1:8080/health || exit 1
~~~

This is an **example snippet**; the image must contain `wget` (or equivalent), and the app must serve `/health`.

### Three distinct layers

| Layer | Question | Limitation |
| --- | --- | --- |
| Process/task `RUNNING` | Is the container process running? | May not have initialized caches, schemas, or listeners yet. |
| Container healthcheck | Did a local probe pass? | Often just liveness; doesn't prove real request handling. |
| External readiness/SLO | Do business requests via ingress/auth/DB succeed? | Must be measured by clients/LBs/monitors; Swarm doesn't evaluate all SLOs. |

Dead or unhealthy tasks trigger replacement under Swarm/runtime rules; how failures count against update windows depends on healthcheck/restart/update-monitor config. **Never assume a “healthy” check acts as a strict Swarm traffic gate like a separate Kubernetes readiness probe.**

### Recommendations

- Separate `/live` (process alive) from `/ready` (able to serve) where feasible.
- Healthchecks must never run destructive DB migrations or heavy writes.
- Test **real requests through ingress** and track business latency/errors during canary/rolling rollouts.
- Set `update-monitor` long enough for early startup crashes to surface, without mistaking it for canary observability.

## 18. Graceful shutdown and stop grace period

When stopping an old task, Docker sends the stop signal (typically `SIGTERM` per image/runtime config) and waits for graceful exit before force-killing after timeout.

~~~bash
docker service update \
  --stop-grace-period 30s \
  my_api
~~~

To prevent severed requests:

1. The main process handles stop signals directly without shell wrappers swallowing them.
2. Stop accepting new requests or mark unavailable for load balancers.
3. Finish in-flight requests within the grace timeout.
4. Ensure queue workers ACK/requeue cleanly with idempotency.
5. Close resources/network sockets and exit cleanly.

**Never count on `start-first` alone for zero downtime** if the app ignores `SIGTERM` or load balancers keep routing to stopping tasks.

## 19. Updating images: tags, digests, and node consistency

A tag like:

~~~text
registry.example.org/team/api:2.0
~~~

can be repointed to another artifact by registry policy. Swarm managers normally try resolving tags to digests at service create/update so workers pull identical content, yet **resolution can fail** due to network, auth, or registry issues.

### Risks of unpinned artifacts

- Node A runs a different cached image than Node B.
- A registry tag mutates mid-rollout.
- A node lacks registry pull access or matching platform architecture.
- Rolling back to the old spec fails if the old tag/image was deleted from registry/cache.

**Practice:** pin image digests/multi-platform indexes from trusted sources, retain old artifacts for rollback, grant least-privilege pull credentials, and test pulls across nodes.

~~~bash
# Inspect the image reference the service wants to run.
docker service inspect \
  --format '{{.Spec.TaskTemplate.ContainerSpec.Image}}' \
  my_api
~~~

Never mistake a release-note tag for the **actual pinned digest** running on the service. Passing `--no-resolve-image` alters digest pinning; evaluate node content consistency accordingly.

## 20. Registry credentials and image access during rollback

For private registries, managers and workers need pull access to the exact artifact:

~~~bash
# Illustrative: forwards current registry auth to Swarm agents when needed.
docker service update \
  --with-registry-auth \
  --image REGISTRY_HOST/team/app@sha256:ACTUAL_DIGEST \
  my_api
~~~

Run only when authorized to distribute credentials per organizational policy. `REGISTRY_HOST` and `ACTUAL_DIGEST` are placeholders. `--with-registry-auth` does not guarantee:

- The old image still exists in the registry at rollback time.
- Tokens haven't expired or been revoked.
- The registry responds fast enough and is reachable from all nodes.
- The artifact supports each node's OS/CPU architecture.

**Never pass registry passwords via `docker service update --env-add`**, image labels, or public logs. Use scoped credential management suited to your infrastructure.

### An often-missed rollback requirement

If you deploy V2 and immediately purge V1 to save registry space, Swarm remembers **spec V1** yet workers cannot pull V1 during rollback. Artifact retention is part of **rollback readiness**, not merely storage cleanup.

## 21. Placement, node availability, and resources affect rollouts

Replacement tasks need eligible nodes to schedule:

| Condition | Rollout symptom | Diagnostic path |
| --- | --- | --- |
| Overly tight placement constraints | Tasks `Pending` or `Rejected`. | `docker service inspect`, `docker node ls/inspect`. |
| CPU/memory reservations exceed capacity | New tasks cannot schedule. | Check resource reservations and node availability. |
| `start-first` requires overlap | V2 task cannot fit while V1 still runs. | Check headroom/placement; consider `stop-first`. |
| Node in `Drain`/`Down` | Tasks relocate; update slows. | Check node availability, networking, agent health. |
| Image pull failure | `Rejected`/`Failed` with pull error. | Registry auth, image/platform, DNS/TLS. |
| Host-mode published port busy | New container fails to bind port. | Publish mode, update order, placement. |
| Local volume exists only on old node | New task lacks expected data. | Storage driver/shared volume/placement constraints. |

### Read-only inspection

~~~bash
docker node ls
docker service inspect --pretty my_api
docker service ps --no-trunc my_api
~~~

`docker node ls` requires appropriate Swarm manager access. **Never drain or edit production node placement just to “unstick an update”** before understanding all services running on that node.

## 22. Networking and availability during overlap

Docker Swarm provides service discovery, VIPs, and the ingress routing mesh. That gives clients stable service names/ports, yet **does not eliminate testing new application versions**.

### Three connection layers

1. **Application:** is the listener bound and handling requests with healthy dependencies?
2. **Swarm service/endpoint:** which tasks are running, is `endpoint_mode` `vip` or `dnsrr`, and are overlays/ingress healthy?
3. **External LB/proxy:** health checks, draining, sticky sessions, connection lifetimes, and retry behavior.

With `start-first`, **more processes than desired replicas** briefly coexist, with V1 and V2 both serving traffic simultaneously.

### Dangerous cases

- API V2 writes a new schema while V1 reads the old schema.
- Clients hold sticky sessions to a stopping V1 task.
- WebSockets/long-polls aren't drained.
- V1 and V2 schedulers fire the same scheduled event twice.
- Host-mode ports allow only one binding per node.

Run external/synthetic traffic checks against release criteria instead of just waiting for Swarm to declare the update done.

## 23. Databases and persistent volumes: spec rollback does not roll back data

Release sequence:

~~~text
T0: Service V1 + database schema S1
T1: Migration S1 -> S2 (data modified)
T2: Deploy service V2 (writes using S2)
T3: V2 fails, Swarm rolls back service -> V1

Problem: V1 may be incompatible with schema S2.
~~~

**Swarm rollback reverts only the service specification**; it never:

- Reverses database migrations.
- Restores updated or deleted rows.
- Transfers local volumes to another node.
- Restores files overwritten by the new container.
- Cancels API side effects sent to queues, email, or payment gateways.
- Reverts external secrets/config objects outside service references.

### Compatibility-safe migration pattern

- **Expand:** add backward-compatible columns/indexes/formats so V1 still runs cleanly.
- **Deploy:** V2 supports old and new formats as needed, guarded by feature flags.
- **Observe:** canary/rolling rollout tracking errors, latency, and data integrity.
- **Contract:** remove legacy schema only once V1 rollback is safely ruled out.

**Never run blind down-migrations in production** simply because Swarm auto-rolled back. DB rollbacks/restores can destroy newly written data; follow DB-native runbooks, consistent backups, and business-owner approval.

## 24. Stateful services and local volumes across multiple nodes

In Swarm, named volumes using the default `local` driver belong to **a specific host node**. Moving a service task to another node never migrates local volume data automatically.

~~~text
Node A: local volume orders-data (dataset A)
Node B: local volume orders-data (dataset B, possibly empty)

Task reschedules to Node B
  -> identical volume name, completely different data
~~~

For databases or stateful workloads:

- Design proper shared/persistent storage or placement affinity plus HA/backups.
- Never start two instances writing to the same data directory unless the DB supports it.
- Rehearse node failures and rollbacks in staging with synthetic data and integrity metrics.
- Even a valid update policy makes a service **see wrong data** if storage/placement is misdesigned.

**This rolling update lesson primarily demonstrates stateless services.** Never turn it into a “DB HA guide” by setting `replicas=3` over a shared volume.

## 25. Worker queues, cron jobs, and hard-to-reverse side effects

When two worker versions overlap (`start-first`), both can consume jobs from the same queue. Without idempotency:

- Retried jobs execute twice.
- V1 and V2 serialize payloads inconsistently.
- Duplicate scheduled jobs fire concurrently.
- Tasks killed mid-side-effect before ACK get redelivered by the queue.

### Safer design patterns

| Risk | Mitigation |
| --- | --- |
| Duplicate job execution | Idempotency keys, transactional outbox/inbox, business deduplication. |
| Long-running jobs | Graceful shutdown, job leases/timeouts, checkpoints, retries. |
| V1/V2 message incompatibility | Versioned message schemas, backward-compatible consumers. |
| Singleton scheduler overlap | Leader election/distributed locks or explicit `stop-first` plan. |
| Committed external side effects | Compensation workflows; never expect Swarm rollback to undo them. |

**Rolling updates orchestrate container lifecycles; they do not provide exactly-once business semantics.**

## 26. Secrets, configs, and dependencies during rollback

Swarm service specs can reference:

- Docker secrets/configs by ID/name.
- Environment variables.
- Network aliases/endpoints.
- Volumes, mounts, and read-only flags.
- Service labels, user, command, and image.

Before deploying, confirm both **V1 and V2** work against retained secrets, config objects, and DB schemas. When V2 introduces a new secret, never delete V1's secret as soon as rollout begins.

### Versioning trap

Secrets and configs are independent immutable objects attached to services; swapping names/references replaces tasks. Rolling back to an old spec fails if its referenced old objects were already deleted.

**Protect sensitive data:** never print secret values in `docker service inspect`, CI logs, health endpoints, or bug reports. Check metadata/references and permitted access only.

## 27. Compose Deploy Specification: expressing policies in YAML

Reference stack policy for Docker Swarm:

~~~yaml
version: "3.8"

services:
  api:
    image: registry.example.org/team/api:2.0
    deploy:
      mode: replicated
      replicas: 4
      update_config:
        parallelism: 1
        delay: 10s
        failure_action: rollback
        monitor: 45s
        max_failure_ratio: 0
        order: start-first
      rollback_config:
        parallelism: 1
        delay: 5s
        failure_action: pause
        monitor: 30s
        max_failure_ratio: 0
        order: stop-first
    healthcheck:
      test: ["CMD", "wget", "-qO-", "http://127.0.0.1:8080/health"]
      interval: 10s
      timeout: 2s
      retries: 3
~~~

**This configuration is illustrative and will not run as-is** without a real image, `wget`, health endpoint, reachable registry, and backend data.

### Key clarifications

- `deploy.update_config` and `deploy.rollback_config` are **Swarm deployment policies**, not Dockerfile flags.
- `parallelism` and `delay` pace task replacement.
- `failure_action: rollback` triggers automatic rollback to the previous spec when failure limits trip.
- `rollback_config.failure_action` accepts only `pause` or `continue`.
- `healthcheck` is a process-level signal; verify integration with real workloads/traffic.

The Docker Compose Specification serves multiple runtimes; `deploy` behavior depends on the orchestrator. **Never use `docker compose up` to rehearse Swarm rolling updates.**

## 28. How does `docker stack deploy` differ from `docker compose up`?

~~~bash
# Run only on an authorized swarm manager.
docker stack deploy -c stack.yml demo
docker stack services demo
docker stack ps --no-trunc demo
~~~

Docker Docs note `docker stack deploy` still parses **legacy Compose file version 3 format** and is **not fully compatible** with the modern Compose Specification. Therefore:

- Never assume all Compose properties (`build`, `depends_on`, `profiles`, `develop`...) execute under `stack deploy` like local Compose.
- Swarm requires images already **built and pushed** to a registry workers can pull from; `docker stack deploy` never replaces `docker compose build`.
- Check which fields the parser supports; unsupported options may be ignored or trigger warnings.
- Verify service `Spec.UpdateConfig` after `stack deploy` when using `deploy.update_config`.
- Running `stack deploy` alongside separate `docker service update` automation risks configuration drift.

**Never run both a `stack deploy` pipeline and a `service update` pipeline against the same service** without a clear source-of-truth/idempotency model—re-applying the stack overwrites CLI hotfixes.

## 29. Declarative stack rollouts: maintaining a single source of truth

Typical CI/CD flow:

~~~text
Source commit + tested image digest
       |
       v
Stack manifest (policy + digest + configs)
       |
       v
docker stack deploy -c stack.yml PROD_STACK
       |
       v
docker stack services / ps --no-trunc
       |
       v
service inspect UpdateStatus + external canary metrics
       |
       v
approve/hold/rollback per runbook
~~~

If auto-rollback triggers, the repository's stack manifest **may still point to V2**, while Swarm has reverted to V1. If CI automatically runs `docker stack deploy` again with the V2 manifest, it will **re-deploy the broken version**.

### Required actions on rollback

1. Log the rollback event and release ID.
2. Freeze automated re-deployments of the failing artifact.
3. Update the source-of-truth commit/feature flags per process.
4. Perform root-cause analysis rather than looping the same broken spec.
5. Re-enable deploys only with a verified fix or approved exception.

**Runtime rollback and Git revert are separate operations.** Neither automatically updates the other.

## 30. Stop conditions: task failures are one signal, not the entire SLO

Distinguish three signal sets:

| Signal | Can Swarm react automatically during update? | Who owns it? |
| --- | --- | --- |
| Task fails to start or exits abnormally within monitor window | Yes, per update controller. | Swarm manager/runtime. |
| Healthcheck reports unhealthy leading to task failure per Engine/runtime | Can affect lifecycle and update tracking; verify version/config. | App healthcheck + Docker Engine. |
| HTTP 5xx, p95 latency, business conversion, dependency failures, corrupt data | Not understood automatically via `update-monitor` alone. | SRE/observability/canary gates. |
| Functional regression surfacing an hour later | Outside the update monitor window. | Continuous monitoring and manual rollback/hotfix policy. |

### Sample release gate

- At least desired replica count `RUNNING`.
- Zero unexpected failed/rejected tasks in `docker service ps`.
- Synthetic requests through VIP/ingress succeed.
- Error rate/latency within defined SLO thresholds.
- Dependency health (DB/queue/storage) verified safely.
- Data/schema confirmed able to roll back to V1 if needed.
- Authorized approver or reliable automation able to halt rollout on metric degradation.

**Docker Swarm does not infer SLO thresholds automatically.** Halting rollouts on 5xx spikes requires external controllers/automation or operator `docker service rollback`.

## 31. Distinguishing failure action from restart policy

**Update policy** answers: if transitioning tasks to a new spec fails, should the **rollout** pause, continue, or revert?

**Restart policy** answers: when **an individual task/container** fails or finishes, should the scheduler create a replacement task and under what limits?

~~~yaml
services:
  api:
    image: example/api:2.0
    deploy:
      replicas: 3
      restart_policy:
        condition: on-failure
        delay: 5s
        max_attempts: 3
        window: 60s
      update_config:
        parallelism: 1
        monitor: 30s
        failure_action: rollback
        max_failure_ratio: 0
~~~

This illustrates both policies in the Compose Deploy Specification; the placeholder image does not exist.

### Interaction between the two layers

An early process exit triggers task restart attempts. Repeated failures inside the update monitor window flag an update failure. Still, **restart policy and update policy remain distinct mechanisms**; verify both via `docker service ps --no-trunc` and `UpdateStatus`.

### Never “fix” rollout failures with infinite retries

If V2 crashes due to a missing config, endless restarts will not conjure the config—they only generate load, log noise, and confusion. Halt the broken rollout, preserve logs/errors, and roll back or fix config cleanly.

## 32. Monitor window vs. startup duration

Suppose image V2 takes:

~~~text
Pull image:          20 s
Init runtime:        10 s
Warm cache:          35 s
Business readiness: +10 s
~~~

With `update-monitor=5s`, crashes during cache warmup fall outside the update window. Yet raising `monitor=5m` helps little if you check only **process alive** without application readiness or SLO signals.

### Timing design steps

1. Measure startup distributions on staging or production-like nodes.
2. Separate pull/scheduling time from application initialization.
3. Tune healthcheck `start-period`/interval/retries to avoid false positives.
4. Set `update-monitor` long enough to catch **task-lifecycle-visible** startup failures.
5. Run external canary/synthetic probes for business logic, timeouts, latency, and 5xxs.
6. Never raise `max-failure-ratio` just to mask known startup errors.

**Note:** timings above are purely illustrative; every app differs, and `monitor` never replaces canary gating.

## 33. Interpreting `Pending`, `Rejected`, `Failed`, and `Shutdown` tasks

| Task state | What to inspect | What not to assume |
| --- | --- | --- |
| `Pending` | Scheduling/node resources, constraints, image, capacity. | Don't assume V2 code is broken. |
| `Preparing`/`Starting` | Pull/setup/mount/startup progress. | Don't assume readiness succeeded. |
| `Running` | Process is up; check health/app. | Don't assume SLOs pass. |
| `Rejected` | Node/daemon rejected task: image/device/network. | Don't assume scaling up fixes it. |
| `Failed` | Exit code/errors, health failure, runtime issues. | Don't ignore if update paused. |
| `Shutdown` | Desired task stopped during update/scale/rollback. | Don't treat every `Shutdown` as an error. |
| `Orphaned` | Manager lost track of task/node issue. | Check node availability and reconciliation. |

### Core diagnostic commands

~~~bash
docker service ls
docker service ps --no-trunc my_api
docker service inspect --pretty my_api
docker service inspect --format '{{json .UpdateStatus}}' my_api
docker node ls
~~~

**Never run `docker service rm my_api` just because tasks failed.** Deleting a service destroys infrastructure rather than recovering rollouts or data.

## 34. Verification criteria after update or rollback

| Scope | Minimum evidence |
| --- | --- |
| Desired spec | `docker service inspect` shows intended image/digest/env/policy. |
| Tasks | `docker service ps --no-trunc` shows expected Running replicas without unexpected failures. |
| Update controller | `.UpdateStatus.State` completed/rolled back cleanly with consistent message. |
| Networking | Synthetic probes succeed through published endpoint/ingress. |
| Application | Core business transactions and response schemas pass. |
| Data | DB schema compatible; zero corruption or lost records from side effects. |
| Observability | Logs/metrics sufficient for investigation without leaking secrets. |
| Deployment record | CI/source-of-truth matches live artifact, preventing re-deploy of failed build. |

**`docker service ls` showing `3/3` is necessary but insufficient.** It confirms task count only, not 100% business request success.

## 35. Lab A — Safe environment and prerequisites

Goal: create a **stateless replicated service** on a **dedicated single-node Swarm**, update an environment variable, force the new task to exit 42, and observe update failure plus **automatic rollback**.

### Safety before starting

- Use only a Docker Engine/VM/test daemon **you fully administer with zero critical workloads**.
- Never run Swarm-mutating commands if Docker CLI points to a production or shared cluster.
- Lab requires a Swarm manager. Swarm service commands fail on non-Swarm daemons or worker endpoints.
- `alpine:3.21` must be pullable or already in the lab node's local image cache.
- Zero volumes, secrets, host bind mounts, published ports, Docker sockets, or privileged containers.
- Never run `docker swarm leave --force` for “cleanup” if the Engine already belonged to a Swarm prior to this lab.
- Confirm `sw006-demo` is unused; if taken, pick another name and substitute consistently.
- CLI examples below use **Bash/Zsh/WSL** syntax. On native PowerShell, write single-line commands with adjusted quoting instead of copying Bash `\` line continuations.

### Read-only preflight

~~~bash
docker context show
docker version
docker info --format 'Engine={{.Name}} Swarm={{.Swarm.LocalNodeState}} Manager={{.Swarm.ControlAvailable}}'
docker service ls
docker image ls alpine
~~~

If `docker service ls` reports `"not a swarm manager"`, **stop before mutating services**. Continue only after verifying you are on a dedicated lab Engine.

### Initialize Swarm if the lab Engine is brand new

On a **dedicated lab Docker Engine not yet in a Swarm**:

~~~bash
docker swarm init
docker node ls
~~~

`docker swarm init` alters infrastructure state, so run it only when **intentionally preparing a test VM/Engine**. Multi-NIC hosts may ask for `--advertise-addr`; supply the **real** lab host IP, never an invented one. On an already-initialized authorized lab Swarm, skip `init`, ensuring manager permissions and zero unrelated workloads.

### Single-node Swarm interpretation limits

A Swarm manager can run tasks on itself if `Active`/eligible. You will see authentic update/rollback controller behavior, yet **this does not simulate**:

- Distributed image pulls across multiple nodes.
- Node failures or multi-manager quorum.
- Network partitions or multi-host overlays.
- True cluster placement availability and HA.

Treat this lab as an **update controller exercise**, not full Swarm HA testing.

## 36. Lab B — Creating a service with explicit update/rollback policies

In Bash/Zsh/WSL, after preflight:

~~~bash
docker service create \
  --name sw006-demo \
  --replicas 3 \
  --restart-condition none \
  --update-parallelism 1 \
  --update-delay 2s \
  --update-order stop-first \
  --update-monitor 10s \
  --update-max-failure-ratio 0 \
  --update-failure-action rollback \
  --rollback-parallelism 1 \
  --rollback-delay 2s \
  --rollback-order stop-first \
  --rollback-monitor 10s \
  --rollback-max-failure-ratio 0 \
  --rollback-failure-action pause \
  --log-driver json-file \
  --log-opt max-size=2m \
  --log-opt max-file=2 \
  --env LAB_FAIL=0 \
  --env LAB_LABEL=v1 \
  alpine:3.21 \
  sh -c 'if [ "$LAB_FAIL" = "1" ]; then echo "intentional_failure"; exit 42; fi; echo "started:$LAB_LABEL"; exec sleep 3600'
~~~

### What does the service run?

~~~sh
if [ "$LAB_FAIL" = "1" ]; then
    echo "intentional_failure"
    exit 42
fi

echo "started:$LAB_LABEL"
exec sleep 3600
~~~

This script runs inside `sh -c`. When `LAB_FAIL=0`, tasks print a startup line and run `sleep`. When `LAB_FAIL=1`, tasks **exit 42** before sleeping. Nothing touches external systems or host storage.

### Why these policy settings?

- `3 replicas` clearly shows batch-by-batch task replacement.
- `parallelism=1` keeps task history easy to read.
- `delay=2s` speeds up the lab; size production delays properly.
- `monitor=10s` catches immediate startup exits.
- `max-failure-ratio=0` triggers failure handling on the first failed task.
- `failure-action=rollback` requests automatic spec reversion.
- `restart-condition=none` avoids retry loops cluttering the demo; **not a default recommendation for continuous production services**.
- `json-file` enables `docker service logs` in the lab; `2m×2` caps local log usage.
- Tasks sleep up to 3600 seconds unless removed; clean up afterward with `docker service rm sw006-demo` to avoid lingering processes.

## 37. Lab C — Inspecting initial policy and state

~~~bash
docker service ls
docker service inspect --pretty sw006-demo
docker service inspect --format '{{json .Spec.UpdateConfig}}' sw006-demo
docker service inspect --format '{{json .Spec.RollbackConfig}}' sw006-demo
docker service inspect --format '{{json .Spec.TaskTemplate.ContainerSpec.Env}}' sw006-demo
docker service ps --no-trunc sw006-demo
docker service logs --tail 20 sw006-demo
~~~

Expected:

- Replicated service reaches `3/3` Running tasks **after scheduling/startup completes**.
- `UpdateConfig` shows `Parallelism=1`, `Delay` ~2s, `FailureAction=rollback`, `MaxFailureRatio=0`.
- `RollbackConfig` shows its independent policy.
- `Env` contains `LAB_FAIL=0` and `LAB_LABEL=v1`.
- Logs print `started:v1` for started tasks.

**Do not expect literal JSON formatting identical to examples**: Engine API durations often print in nanoseconds, field order varies by version, and zero/default fields may be omitted.

### Separating service and tasks

~~~text
Service name: sw006-demo
Replicated slots: sw006-demo.1, sw006-demo.2, sw006-demo.3
Task IDs: fresh IDs generated on each update
~~~

Use `docker service ps --no-trunc` to inspect full task IDs and error messages rather than guessing container names and running `docker exec` on the manager.

## 38. Lab D — Successful rolling update with a small change

Change only the label variable without changing image or command:

~~~bash
docker service update --env-add LAB_LABEL=v2 sw006-demo
~~~

**Note:** `--env-add` adds or updates service environment variables; changing `LAB_LABEL` **alters the task template**, causing Swarm to replace tasks per the configured update policy.

### Read the results

~~~bash
docker service inspect --format '{{json .UpdateStatus}}' sw006-demo
docker service inspect --format '{{json .Spec.TaskTemplate.ContainerSpec.Env}}' sw006-demo
docker service ps --no-trunc sw006-demo
docker service logs --tail 30 sw006-demo
~~~

Once rollout completes, expect:

- `UpdateStatus` reaches `completed`.
- `LAB_LABEL=v2` appears in the service spec.
- New tasks log `started:v2`.
- V1 tasks appear as `Shutdown` in task history.

**Why treat an env change as a new release?** Modifying the service spec simulates deployment; production updates normally change the image digest and possibly configs/secrets. Using an env var avoids building/pushing a second lab image.

## 39. Lab E — Injecting a deliberate task failure to observe auto-rollback

Run only once `LAB_FAIL=0` and `LAB_LABEL=v2` are confirmed:

~~~bash
docker service update --env-add LAB_FAIL=1 sw006-demo
~~~

This asks Swarm to launch new tasks with `LAB_FAIL=1`. Each new task will:

1. Start the shell script.
2. Print `intentional_failure`.
3. Run `exit 42`.
4. Be counted as an update failure by the update controller per policy.

Because `--update-max-failure-ratio=0` and `--update-failure-action=rollback`, Swarm is configured to **automatically revert to the previous service spec** upon detecting update failure—here, the successful update with `LAB_LABEL=v2` and `LAB_FAIL=0`.

### Observe, never guess

~~~bash
docker service inspect --format '{{json .UpdateStatus}}' sw006-demo
docker service ps --no-trunc sw006-demo
docker service ls
docker service logs --tail 40 sw006-demo
~~~

Expected sequence:

~~~text
UpdateStatus.State: rollback_started -> rollback_completed
Failed new task:    Failed / non-zero exit code 42
Post-rollback task: Running, service env LAB_FAIL=0
~~~

This represents **expected behavior when the Engine executes the policy and records the failure**—not live captured output. Intermediate states or history limits may vary slightly.

### Verify after rollback

~~~bash
docker service inspect \
  --format '{{json .Spec.TaskTemplate.ContainerSpec.Env}}' \
  sw006-demo

docker service inspect \
  --format '{{json .UpdateStatus}}' \
  sw006-demo

docker service ps --no-trunc sw006-demo
~~~

Pass criteria:

- Desired env has reverted to `LAB_FAIL=0`.
- Healthy tasks replace failed tasks via rollback.
- Service returns to desired replica count with zero failed tasks among **desired running tasks**.

Old failed tasks remain in `docker service ps` as **history**; do not try removing task entries manually. If `rollback_paused` appears or replicas stay short, **do not mark the lab PASS**; consult the troubleshooting table.

## 40. Lab F — Contrasting auto-rollback with `pause`

*Optional step*, run only on lab service `sw006-demo` after auto-rollback stabilizes. First change the **policy** without touching the image:

~~~bash
docker service update --update-failure-action pause sw006-demo
docker service inspect --format '{{json .Spec.UpdateConfig}}' sw006-demo
~~~

Once the policy update is confirmed, trigger the failure again:

~~~bash
docker service update --env-add LAB_FAIL=1 sw006-demo
docker service inspect --format '{{json .UpdateStatus}}' sw006-demo
docker service ps --no-trunc sw006-demo
~~~

With `pause`, the update controller halts rollout after the failure **without reverting to the safe spec**. The service may hold **mixed tasks** or sit short of replicas.

### Operator decision

In this lab, recover to the previous safe spec:

~~~bash
docker service rollback sw006-demo
docker service inspect --format '{{json .UpdateStatus}}' sw006-demo
docker service inspect --format '{{json .Spec.TaskTemplate.ContainerSpec.Env}}' sw006-demo
docker service ps --no-trunc sw006-demo
~~~

Once rollback completes, `LAB_FAIL` returns to `0` per the prior spec. **Never re-run `docker service update sw006-demo` blindly before fixing the crash root cause**, as it simply resumes the broken release.

**Watch `.PreviousSpec` carefully:** after multiple policy updates or image edits, `.PreviousSpec` may differ from this exact lab sequence. **Always inspect `.PreviousSpec` and `.Spec`** before triggering rollback. In production, store release specs/digests in CI artifacts.

## 41. Lab G — Manual rollback of a successful update

This step shows rollback doesn't require a task crash. While the lab service is **stable with `LAB_FAIL=0`**, record the baseline:

~~~bash
docker service inspect --format '{{json .Spec.TaskTemplate.ContainerSpec.Env}}' sw006-demo
docker service ps --no-trunc sw006-demo
~~~

Update the label to a new value:

~~~bash
docker service update --env-add LAB_LABEL=v3 sw006-demo
docker service inspect --format '{{json .UpdateStatus}}' sw006-demo
~~~

After the update completes and you verify the previous safe spec is the target you want back, trigger a manual rollback:

~~~bash
docker service rollback sw006-demo
docker service inspect --format '{{json .UpdateStatus}}' sw006-demo
docker service inspect --format '{{json .Spec.TaskTemplate.ContainerSpec.Env}}' sw006-demo
~~~

**Key points:**

- Rollback is a **service spec transition** that replaces tasks per rollback config.
- The target version comes from the **actual previous service specification**, not necessarily `LAB_LABEL=v2` if intermediate updates occurred.
- Even a technically successful update can be rolled back manually when external canaries/SLOs detect business bugs.

If unsure about `.PreviousSpec` or seeing task failures, skip this optional step and inspect read-only rather than issuing repeated mutations.

## 42. Lab H — Cleaning up only your lab service and Swarm

### Delete only the lab service you created

~~~bash
docker service inspect sw006-demo
docker service rm sw006-demo
docker service ls
~~~

**Never** run `docker service rm` on other services, delete cluster images/volumes, or use `docker system prune` for cleanup.

### If you initialized a dedicated lab Swarm

A single-node Swarm on a **dedicated Engine/VM that was empty before the lab** may be shut down or destroyed per your learning environment policy.

**Never run `docker swarm leave --force` on a manager of an active cluster** just to “clean up.” That alters membership/quorum/control plane and breaks all services. On a shared manager, remove strictly `sw006-demo` after verifying ownership and **leave the Swarm intact**.

### Expected post-cleanup state

- Zero `sw006-demo` services or active tasks remain.
- Zero lab volumes, bind mounts, or secrets (the lab created none).
- `alpine:3.21` may remain cached for other workloads; **do not delete it blindly**.
- Shared Docker Engine/Swarm membership stays unchanged.

## 43. Optional stack lab — Declarative policy equivalent

With an **authorized Swarm test cluster/manager**, you can deploy a port-less, volume-less Alpine stack.

Create `stack.yml` in a dedicated lab folder:

~~~yaml
version: "3.8"

services:
  watcher:
    image: alpine:3.21
    command: ["/bin/sh", "-c", "echo started; exec sleep 3600"]
    deploy:
      mode: replicated
      replicas: 3
      restart_policy:
        condition: none
      update_config:
        parallelism: 1
        delay: 2s
        order: stop-first
        monitor: 10s
        max_failure_ratio: 0
        failure_action: rollback
      rollback_config:
        parallelism: 1
        delay: 2s
        order: stop-first
        monitor: 10s
        max_failure_ratio: 0
        failure_action: pause
    logging:
      driver: json-file
      options:
        max-size: "2m"
        max-file: "2"
~~~

This file **targets `docker stack deploy` (legacy Compose v3 subset)**. Running `docker compose up` does not simulate Swarm rolling updates.

### Deploy and inspect

~~~bash
docker stack deploy -c stack.yml sw006lab
docker stack services sw006lab
docker stack ps --no-trunc sw006lab
docker service inspect --format '{{json .Spec.UpdateConfig}}' sw006lab_watcher
docker service inspect --format '{{json .Spec.RollbackConfig}}' sw006lab_watcher
~~~

### Controlled update

Change `command` from `echo started` to `echo updated` in the **same file**, then:

~~~bash
docker stack deploy -c stack.yml sw006lab
docker stack ps --no-trunc sw006lab
~~~

Changing `command` alters the service task template, triggering a rolling update per policy. **Do not switch straight to a nonexistent image to test rollback**: pull/registry/manifest failures may reject tasks differently than an in-container runtime exit.

### Scoped stack cleanup

~~~bash
docker stack rm sw006lab
~~~

This removes the **lab stack** and its scoped services/resources; run only after verifying `sw006lab` is yours and holds no unrelated workloads/data. Because Swarm removal is asynchronous, verify via `docker stack ls`/`docker stack services`. **Never accidentally delete a similarly named production stack.**

**Do not run** lab `sw006-demo` and stack `sw006lab` concurrently on low-resource hosts or when observing one cleanly, to avoid mixing task histories/metrics.

## 44. Case study: rolling update paused while part of the service runs V2

### Context

A 6-replica service updates with `parallelism=2` and `failure_action=pause`. In the first batch, one V2 task reaches `RUNNING`, while the other crashes inside the monitor window. The controller pauses rollout.

~~~text
Shortly after pause:
  V1 V1 V1 V1 V2 FAILED(V2)
                 ^ new version is partially live
~~~

**Common misunderstanding:** “Update paused” does not mean “Swarm reverted all slots to V1.”

### Proper actions

1. Inspect `UpdateStatus`, `docker service ps --no-trunc`, and task errors.
2. Determine whether V2 is serving traffic or writing to DBs/queues.
3. If the fault is a missing config/image with no data side effects, consider `docker service rollback`.
4. If V2 already wrote new-format data, assess compatibility/backups before rolling back.
5. If fixing forward, fix the artifact/config and run a canary-checked update.

**Never run `docker service update SERVICE` to resume blindly** while a faulty V2 instance may already be running. Resume only after confirming root cause and fix.

## 45. Case study: auto-rollback reports completed, yet HTTP 5xx spikes

V2 ships a business-logic bug: the process doesn't crash and `/health` returns 200, yet an API route returns 500 on real payloads. Swarm sees `RUNNING` tasks and finishes rollout; SLO dashboards detect the failure later.

**Why didn't the policy catch it?** The update monitor watches task-lifecycle failures; it cannot evaluate every HTTP, DB, or business metric.

### Safeguards

- Run synthetic canary requests using representative payloads.
- Shift traffic gradually at ingress/proxies if supported.
- Alert on 5xx/p95 spikes with authorized operators or automation ready to trigger manual rollback.
- Retain the V1 image and compatible schemas so rollback truly restores service.
- After rollback, verify **real HTTP requests**, not solely `UpdateStatus=rollback_completed`.

**Lesson:** Rolling updates are a **task orchestration mechanism**; canary releases are a **traffic-driven quality verification process**.

## 46. Case study: `start-first` prevents new tasks from scheduling

A single-replica service consumes nearly all reserved memory available on a node. An operator enables `start-first` to avoid downtime. The new task requires extra memory reservation, yet the node lacks spare capacity.

Result:

- V1 task remains running.
- V2 task stays `Pending` or `Rejected`.
- Update stalls and may fail per policy.

### Diagnostics

~~~bash
docker service ps --no-trunc SERVICE_NAME
docker service inspect --pretty SERVICE_NAME
docker node ls
~~~

Inspect resource reservations, constraints, and scheduling headroom. If using host-mode fixed ports, also check port contention.

### Options

1. Add node capacity/headroom before releasing.
2. Tune resource requests if capacity-tested—never shrink numbers blindly at the cost of OOMs.
3. Consider `stop-first` when brief downtime is acceptable under a maintenance plan.
4. Scale across multiple replicas/nodes behind an external LB if high availability is required.

**Lesson:** `start-first` is an **execution scheduling rule**, not a magic zero-downtime guarantee.

## 47. Case study: V1 rollback fails because a migration altered the schema

Before release, the team runs a migration **renaming/dropping a column** V1 still queries. V2 then fails deployment, and Swarm auto-rolls back tasks to image V1.

V1 starts, yet database queries fail immediately because the old schema is gone.

### Root causes

- The rollback engine restores only the service spec, not DB schemas or records.
- Auto-rollback triggers on task failures without understanding data compatibility.
- The migration skipped expand/contract, leaving zero safe rollback window.

### Design solution

- Execute backward-compatible schema **expand** steps before V2 rollout.
- Use feature flags or dual-write/dual-read during transitional format changes.
- Run schema **contract** only after the new version stabilizes and the V1 rollback window closes.
- Maintain DB-native backups/snapshots/restore plans and verify consistency.
- Assign a migration owner with explicit rules when rollback is no longer safe.

**Never run ad-hoc down-migrations to “force DB back to V1”** if doing so destroys valid newly committed records.

## 48. Case study: CI re-deploys V2 right after auto-rollback

Pipeline sequence:

~~~text
Step 1: docker stack deploy -c stack.yml prod
Step 2: sees CLI exit 0, marks release succeeded
Step 3: periodic Git reconciler -> re-deploys stack.yml (still pointing to V2)
~~~

When V2 crashes, Swarm auto-rolls back to V1. Yet `stack.yml` in Git **still specifies V2**. The reconciler/CI re-applies the file and re-breaks production.

### Fix

1. Report CI release success only after verifying service update status **and** application health/SLOs.
2. On rollback, mark the release **failed/reverted** and pause automated re-deploys of the failing artifact.
3. Update the declarative source of truth back to the safe digest or ship a fixed V2 via proper workflow.
4. Monitor `"rollback_completed"` events instead of mistaking them for V2 success.
5. Link release IDs across CI, service specs, digests, and metrics.

**Lesson:** A failed rollout must update both **Swarm runtime state** and **pipeline/source-of-truth**, otherwise failures loop endlessly.

## 49. Case study: multi-node update fails on image registry access

V2 is built on a laptop, tagged locally on the manager, and never pushed to a registry reachable by workers. Tasks scheduled on the manager start cleanly; tasks scheduled on workers fail with `Rejected` or pull errors.

### Why

- Swarm never transfers local images automatically from managers to workers.
- Every node chosen by the scheduler must resolve/pull the image reference independently.
- Registry auth, TLS, image platform, and network reachability are hard rollout/rollback dependencies.

### Fix

- Build/push images to a registry accessible from all eligible nodes.
- Pin matching digests/platforms and verify image availability/retention.
- Use `--with-registry-auth` intentionally when credential distribution is permitted.
- Read full task errors from `docker service ps --no-trunc`.
- Never spam `--force` hoping an image “magically appears.”

**Never blame V2 application code** if tasks fail before starting due to registry/image pull errors.

## 50. Troubleshooting table: unexpected update/rollback behavior

| Symptom | Hypothesis | Check / action |
| --- | --- | --- |
| `docker service update` says not a swarm manager | CLI targeting non-Swarm daemon or worker. | `docker context show`, `docker info`; point to authorized manager. |
| Changing parallelism doesn't replace tasks | Policy edited without changing task template. | Inspect spec; use `--force` only for intentional rolling restart. |
| Update replaces all tasks at once | `parallelism=0` or unexpected policy. | Inspect `.Spec.UpdateConfig`. |
| Update takes longer than expected | Image pulls, monitor, delay, scheduling, limits. | Check task states, node status, collector logs. |
| New task `Pending` with `start-first` | Insufficient headroom/reservation/placement. | Check node resources, constraints, overlap. |
| New task `Rejected` on port bind | Host-mode fixed port occupied. | Check publish mode, order, placement. |
| Task `Rejected` on image pull | Registry auth/network/digest/platform mismatch. | `service ps --no-trunc`, node diagnostics. |
| `UpdateStatus` is `paused` | Failure threshold exceeded under `pause`. | Inspect task errors; roll back or fix forward; don't blind-resume. |
| Auto-rollback didn't trigger | `failure_action` not rollback, failure outside monitor, or not recorded. | Inspect update policy/window and task states. |
| Auto-rollback started yet won't finish | V1 image/secret/storage missing or rollback task fails. | `RollbackConfig`, `UpdateStatus`, `service ps`. |
| `rollback_paused` | Rollback exceeded failure threshold. | Inspect task errors, artifacts/secrets/placement; run incident response. |
| `continue` drops multiple replicas | Controller advances despite failing tasks. | Re-evaluate policy; halt rollout and recover. |
| `service ls` shows `3/3` yet API 5xxs | `RUNNING` ≠ app readiness. | Synthetic probes, latency, app logs. |
| Healthcheck returns 200 yet DB fails | Probe too shallow or skips key path. | Design meaningful readiness/business probes. |
| No output from `docker service logs` | Driver other than `json-file`/`journald`. | Check logging backend or node-level logs. |
| Old tasks missing from `service ps` | Task history limit/GC pruned them. | Check centralized logs and release events. |
| V1 rollback starts yet DB queries fail | Incompatible schema/data side effects. | DB runbook, expand/contract, backup validation. |
| V1 fails to pull during rollback | Old artifact purged or credentials expired. | Check registry retention and auth. |
| CI re-deploys V2 after rollback | Stack manifest/source-of-truth not updated. | Release gates and reconciler controls. |
| Multi-node tasks run mismatched images for same tag | Inconsistent tag resolution/caches/digests. | Pin digests and verify artifacts across nodes. |
| Empty local volume after reschedule | Dataset bound to another node. | Storage driver, placement, data recovery plan. |
| Scheduled job runs twice during update | `start-first` overlap without leader lock. | Add idempotency/leader election or use `stop-first`. |
| Task killed too fast during stop | Short grace period or process ignores `SIGTERM`. | Fix app shutdown handling and `--stop-grace-period`. |
| `docker compose up` ignores `update_config` | Not using the Swarm service update controller. | Use `docker stack deploy`/`service update` on Swarm. |
| Stack deploy ignores `build` | Legacy stack deploy never builds images. | Prebuild/push images and deploy digests. |
| Manual rollback reverts to unexpected spec | `.PreviousSpec` shifted across multiple updates. | Inspect current/previous specs; track versioned release artifacts. |
| Rollback doesn't undo written data | Rollback reverts only service spec/tasks. | Execute data recovery/compensation runbook. |

### Practical investigation sequence

1. **Who?** Context, manager, service ID, deployment/release owner.
2. **What?** `Spec`, `PreviousSpec`, image digest, env/configs/secrets.
3. **Status?** `UpdateStatus`, `service ps --no-trunc`, `service ls`.
4. **Why?** Task errors, logs, image registry, node resources, app code.
5. **Impact?** SLO/traffic, DB/queue/external side effects, stateful storage.
6. **Decision?** Pause, rollback, fix-forward, maintenance/incident action.
7. **Verification?** Task convergence, synthetic traffic, data compatibility.
8. **Postmortem?** CI/source-of-truth, artifact retention, rollback drills, alerts.

## 51. Production runbook: before, during, and after a rolling update

### Before deployment

| Activity | Check question |
| --- | --- |
| Confirm scope | Exact Swarm, context, manager, service, and stack confirmed? |
| Artifact | Image digest/platform tested, pushed, and old version retained? |
| Capacity | Enough headroom for `start-first` and parallel task updates? |
| Readiness | Healthchecks/synthetic transactions catch critical failures? |
| Failure thresholds | `parallelism`, `delay`, `monitor`, `max_failure_ratio` aligned with SLO? |
| Rollback | Rollback policy explicit, V1 pullable, old secrets/configs intact? |
| Database | Schema compatible across V1/V2; migration backed up with clear owner? |
| Observability | Task history, logs, metrics, error budgets, and alerts ready? |
| Authorization | Who is approved to roll out, pause, roll back, and touch nodes? |

### During rollout

1. Record release ID, image digest, and deployment timestamp.
2. Execute one intentional service update; avoid concurrent deployments.
3. Watch `service ps --no-trunc` and `UpdateStatus` across batches.
4. Run synthetic checks/metrics gently without overloading the system.
5. When thresholds trip, **halt expansion** and decide between rollback or fix-forward.
6. On auto-rollback, **prevent CI from continuously re-deploying V2**.
7. Preserve task logs, volumes, and rollback images during incidents.

### After rollout or rollback

1. Verify desired image/spec and replica counts.
2. Verify business transactions, dependency health, error rates, and latency.
3. Check DB/queue side effects and data integrity across versions.
4. Record rollout outcome, logs/digests, and any incident links.
5. Update deployment manifests/source of truth.
6. Prune old images/caches selectively per retention/approval—**never purge rollback artifacts prematurely**.

**This runbook does not replace your organization's change management process.** Production Swarm changes require authorization, clear scope, and recovery plans.

## 52. Self-check questions

**Q1.** Why do Swarm rolling updates normally spawn new tasks/containers instead of modifying files inside a running container?

*Hint:* The service spec is desired state; tasks are replaced to run the new task template.

**Q2.** Does `parallelism=0` mean safest because zero tasks change?

*Hint:* No; it updates all tasks simultaneously.

**Q3.** Does `update-delay=10s` wait for `/ready` to pass?

*Hint:* No. It is a delay between batches, not a readiness probe.

**Q4.** With `failure_action=pause` and one failing V2 task, does Swarm automatically restore all slots to V1?

*Hint:* No. The service may remain a mix of V1 and V2.

**Q5.** What does `failure_action=continue` do?

*Hint:* Keeps updating remaining tasks despite exceeding failure thresholds; increases blast radius.

**Q6.** Where does `failure_action=rollback` revert to?

*Hint:* The previous service specification per rollback mechanism, not an arbitrary earlier version.

**Q7.** Do rollback settings automatically reuse `update_config` verbatim?

*Hint:* No; a separate `RollbackConfig` governs rollback.

**Q8.** Why does `start-first` require headroom?

*Hint:* New tasks start before old tasks stop.

**Q9.** When publishing a fixed host-mode port, will `start-first` always succeed?

*Hint:* No; the old and new tasks collide on the node's host port.

**Q10.** Does `Task RUNNING` equal an app serving valid HTTP with a healthy DB?

*Hint:* No; verify business readiness and traffic separately.

**Q11.** Why might an error occurring after `update-monitor` not trigger auto-rollback?

*Hint:* It occurs outside the controller's update failure evaluation window.

**Q12.** Which CLI command displays untruncated task errors?

*Hint:* `docker service ps --no-trunc SERVICE`.

**Q13.** Does `docker service logs` work with every logging driver?

*Hint:* No; Docker Docs list `json-file` and `journald`.

**Q14.** How do you tell whether a service paused or rolled back?

*Hint:* `docker service inspect .UpdateStatus` combined with task states.

**Q15.** Does `docker service rollback` undo database migrations?

*Hint:* No. It does not revert databases, files, or side effects.

**Q16.** Why retain the V1 image in the registry after deploying V2?

*Hint:* Rollback may require pulling V1 onto another worker.

**Q17.** A 3-replica cluster reports `3/3` in `service ls` while 5xx errors spike. Is the release successful?

*Hint:* No; evaluate SLOs and business readiness.

**Q18.** Why shouldn't you use `docker compose up` to test Swarm `update_config`?

*Hint:* They are separate orchestrators; Swarm uses service/stack commands.

**Q19.** When auto-rollback triggers while a Git stack manifest still references V2, what is the risk?

*Hint:* CI/reconcilers may re-deploy the broken V2 spec.

**Q20.** Do `replicated-job` services use rolling update/rollback policies like long-running replicated services?

*Hint:* No; job modes have distinct update/rollback restrictions.

**Q21.** What failure type does `LAB_FAIL=1` in the lab simulate?

*Hint:* Non-zero exit immediately on startup, caught inside the update monitor window.

**Q22.** If a service triggers rollback yet the old image is gone from the registry, what happens?

*Hint:* Old tasks fail to pull; rollback can fail or pause.

**Q23.** Is `start-first` safe for a singleton scheduler lacking leader election?

*Hint:* Overlapping schedulers can double-run jobs; use locking, `stop-first`, or redesign.

**Q24.** Why should `max_failure_ratio` be chosen per workload rather than always set to `1`?

*Hint:* It defines failure tolerance before pause/rollback, directly controlling blast radius.

## 53. Service rollout/rollback checklist

- [ ] Confirmed target Docker context, manager, service, and authorized scope.
- [ ] Separated Swarm service/stack workflows from local `docker run`/`docker compose up`.
- [ ] Verified replicated/global service mode; never assume job modes roll back.
- [ ] Recorded image digest/platform and confirmed pull access on all target nodes.
- [ ] Retained **previous** image and registry credentials for rollback.
- [ ] Recorded artifact provenance and CI release ID.
- [ ] Reviewed `update-parallelism` and concurrent replacement count.
- [ ] Tuned `update-delay` for observation without mistaking it for a readiness gate.
- [ ] Explicitly configured `update-monitor` and verified it in the service spec.
- [ ] Justified `update-max-failure-ratio` and failure handling per risk appetite.
- [ ] Configured `RollbackConfig` independently from `UpdateConfig`.
- [ ] Picked `start-first`/`stop-first` considering resources, host ports, storage, and side effects.
- [ ] Verified headroom for overlapping tasks when using `start-first`.
- [ ] Implemented graceful shutdown and an appropriate `--stop-grace-period`.
- [ ] Configured meaningful healthchecks with required binaries/endpoints, avoiding false positives.
- [ ] Added synthetic readiness/traffic/business SLO checks beyond task `RUNNING`.
- [ ] Confirmed logging driver supports task observation or centralized log collection.
- [ ] Verified DB/queue/schema backward compatibility across the rollback window.
- [ ] Maintained consistent backups/snapshots for stateful data rather than relying on service rollback.
- [ ] Avoided moving local volumes across nodes without a storage plan.
- [ ] Kept old secrets/config references intact throughout the rollback window.
- [ ] Verified placement constraints and resource reservations.
- [ ] Prevented concurrent deployments causing drift on the same service.
- [ ] Synchronized stack manifests and runtime specs after auto-rollback.
- [ ] Never used `docker stack deploy` as an image builder; built/pushed images beforehand.
- [ ] Confirmed `deploy.update_config` in the actual file took effect in Swarm.
- [ ] Checked task history via `docker service ps --no-trunc`.
- [ ] Verified `.UpdateStatus` and replica counts after every change.
- [ ] Tested manual rollback in staging, understanding it restores only `.PreviousSpec`.
- [ ] Prevented CI from re-deploying a rolled-back version during incidents.
- [ ] Enabled alerts for `paused`, `rollback_paused`, task errors, 5xx spikes, and latency.
- [ ] Avoided arbitrary `--force`, `parallelism=0`, or `continue` in production.
- [ ] Kept Swarm membership/quorum and unrelated services untouched during lab cleanup.
- [ ] Prepared a recovery runbook if **rollback itself fails**.
- [ ] Signed off releases only after functional and data checks pass, not merely `3/3` tasks.

## 54. Summary

**Docker Swarm rolling updates replace tasks in controlled batches while the manager continuously maintains desired service state.** The two primary axes are **replacement rate and ordering** (`parallelism`, `delay`, `order`) and **failure detection and reaction** (`monitor`, `max-failure-ratio`, `failure-action`).

When an update exceeds failure thresholds, Swarm can **pause**, **continue**, or **automatically roll back**. Rollbacks follow an independent `RollbackConfig` (parallelism/delay/order/monitor) and revert to the **previous service specification**. `docker service rollback` lets operators manually revert even when the controller finished updating cleanly yet business metrics degraded.

**No single flag gives automatic zero downtime or data rollback.** `start-first` requires headroom and introduces overlap; task `RUNNING` does not prove readiness; and DB migrations, queue side effects, persistent volumes, and image registry availability sit outside Swarm service rollback.

A disciplined operational flow follows: **pin artifacts → check resource/data compatibility → set explicit policies → roll out in batches → monitor tasks + SLOs → pause/roll back when needed → verify data/traffic → sync source of truth and run postmortems**. The Alpine lab demonstrates failure simulation safely within a controlled scope—never use production as your rehearsal ground.

## Official references

- [Docker Docs — Swarm mode](https://docs.docker.com/engine/swarm/): overview of services, multi-host networking, rolling updates, and desired state.
- [Docker Docs — How services work](https://docs.docker.com/engine/swarm/how-swarm-mode-works/services/): service, task, container, and desired-state reconciliation.
- [Docker Docs — Apply rolling updates to a service](https://docs.docker.com/engine/swarm/swarm-tutorial/rolling-update/): update parallelism/delay, task states, and pause on failure.
- [Docker Docs — Deploy services to a swarm](https://docs.docker.com/engine/swarm/services/): update behavior, monitor/failure ratio, rollback configs, and storage caveats.
- [Docker CLI — docker service create](https://docs.docker.com/reference/cli/docker/service/create/): `--update-*`, `--rollback-*`, restart/health options.
- [Docker CLI — docker service update](https://docs.docker.com/reference/cli/docker/service/update/): update behavior, `--force`, `--env-add`, `--rollback`, and job restrictions.
- [Docker CLI — docker service rollback](https://docs.docker.com/reference/cli/docker/service/rollback/): reverting to the previous service configuration.
- [Docker CLI — docker service inspect](https://docs.docker.com/reference/cli/docker/service/inspect/): `UpdateStatus`, `UpdateConfig`, `RollbackConfig`, and current spec.
- [Docker CLI — docker service ps](https://docs.docker.com/reference/cli/docker/service/ps/): task history, `--no-trunc`, state, and errors.
- [Docker CLI — docker service logs](https://docs.docker.com/reference/cli/docker/service/logs/): logs for Swarm services and logging-driver restrictions.
- [Docker Docs — Compose Deploy Specification](https://docs.docker.com/reference/compose-file/deploy/): `deploy.update_config`, `deploy.rollback_config`, and restart policies.
- [Docker Docs — Deploy a stack to a swarm](https://docs.docker.com/engine/swarm/stack-deploy/): `docker stack deploy`, legacy Compose v3 compatibility, and prebuilt images.
- [Docker CLI — docker stack deploy](https://docs.docker.com/reference/cli/docker/stack/deploy/): stack deployment and options.
- [Docker Docs — Administer and maintain a swarm](https://docs.docker.com/engine/swarm/admin_guide/): node maintenance, scheduling, and `service update --force` effects.
- [Docker Docs — Configure logging drivers](https://docs.docker.com/engine/logging/configure/): driver settings for troubleshooting logs.
- [Docker Docs — Getting started with Swarm mode](https://docs.docker.com/engine/swarm/swarm-tutorial/): manager/worker, single-node lab Swarm, and multi-node prerequisites.
