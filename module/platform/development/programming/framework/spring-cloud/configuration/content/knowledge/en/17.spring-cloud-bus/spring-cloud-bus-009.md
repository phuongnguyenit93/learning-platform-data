# Limitations of the Bus: No Simultaneous Update Transaction Across All Clients

Spring Cloud Bus distributes events between Spring Cloud applications via a message broker such as RabbitMQ or Kafka. With centralized configuration, a refresh event can instruct many Config Clients to reload configuration from Config Server. However, **the Bus does not create a distributed transaction guaranteeing that every client switches configuration at the exact same instant, or that all succeed together or all roll back together**.

Each instance receives the event and executes the refresh within its own process. Timing for event receipt, Config Server connection, property source loading, bean rebinding, and completion can differ. For a window of time, some instances may already run the new configuration while others still run the old configuration. This is an eventual consistency characteristic that must be factored in when designing configuration changes across multiple services.

## 1. The Bus Distributes Events, Not a Transaction Coordinator

Spring Cloud Bus provides a distributed event channel between applications connected to the same broker. When an instance emits a refresh event, the Bus forwards the message through the broker so eligible instances receive and handle it. With the Bus refresh endpoint, the goal is usually to ask clients to reload configuration from their configured source.

General flow:

```mermaid
sequenceDiagram
    participant Op as Operator/CI
    participant A as Client A
    participant B as Client B
    participant C as Client C
    participant MQ as Message Broker
    participant CS as Config Server
    Op->>A: POST /actuator/busrefresh
    A->>MQ: Publish refresh event
    MQ-->>A: Deliver event
    MQ-->>B: Deliver event
    MQ-->>C: Deliver event
    par Independent refreshes
        A->>CS: Load Environment
        CS-->>A: Config response
    and
        B->>CS: Load Environment
        CS-->>B: Config response
    and
        C->>CS: Load Environment
        CS-->>C: Config response
    end
    Note over A,C: Each instance finishes at its own time
```

The broker is responsible for delivering messages according to its configuration and semantics. After receiving the event, each client executes its own refresh logic. There is no default transaction coordinator holding all instances in the old state, waiting for everyone to be ready, and committing the change at a single shared moment.

Thus, the Bus provides a mechanism for **emitting signals and propagating requests**, not ACID transactions spanning the broker, Config Server, JVMs, Spring `Environment`, and running beans.

## 2. Why Can't All Clients Update Simultaneously?

Even when clients receive the same event, completion times still diverge due to:

- **Network and broker latency:** each consumer receives messages at slightly different times; consumers can experience backlog or temporary disconnects.
- **Instance load:** a JVM busy serving requests, running GC, or initializing beans may refresh more slowly than another instance.
- **Config Server reachability:** a client may hit timeouts, DNS errors, TLS/authentication failures, or an overloaded Config Server.
- **Backend differences:** Git, Vault, or composite repositories may return data at varying speeds or one backend may be failing.
- **Bean differences:** one client may have beans requiring simple rebinding, while another has resources that must be closed/reopened or do not support refresh.
- **Offline instances:** an instance restarting, network-partitioned, or not yet connected to the broker may miss the event at emit time.

For example, `billing-api` runs 5 replicas. After emitting a refresh event, 3 replicas may have already loaded the new configuration, 1 replica is still waiting on Config Server, and 1 replica is offline. During that window, requests routed by the load balancer may behave differently depending on which replica handles them.

## 3. Bus Refresh Does Not Guarantee All Beans Update Successfully

The update process involves several independent steps:

1. Producer emits the refresh event.
2. Broker receives and distributes the event.
3. Each client receives the event and begins processing.
4. Client reloads configuration from Config Server.
5. Spring `Environment` is updated and changes are detected.
6. Beans are rebound or `@RefreshScope` beans are refreshed where supported.
7. Application continues operating with the new state.

Success at one step does not prove subsequent steps succeeded. For instance, an HTTP request to publish the event returning success only means the publish/endpoint action was accepted per the implementation; it is not proof that every client fetched configuration, rebound beans, and is ready with the new values.

Some beans cannot be refreshed, some values are read only at startup, and some resources require a restart to take effect. The Bus does not magically make such beans refreshable.

## 4. No All-or-Nothing Semantics or Automatic Rollback

An all-or-nothing distributed transaction typically has two traits: every participant commits together, or if any participant fails, the entire transaction rolls back. Spring Cloud Bus refresh provides no such protocol.

Suppose 10 instances receive an event:

| Instance | Refresh Result |
| --- | --- |
| A–F | Fetched new configuration and rebound successfully |
| G | Loaded `Environment` but required bean failed to apply |
| H | Timed out calling Config Server |
| I | Restarting and has not processed the event |
| J | Disconnected from the broker when the event was published |

Instances A–F do not automatically revert to the old configuration just because G–J failed. The Bus has no shared commit state to undo applied changes. Operations must observe each instance's state and decide to retry, roll out, or issue a compensating change.

If the new configuration causes errors, rollback typically means reverting the repository to a known-good revision or selecting an older label, then issuing a new refresh/rollout. This is **a compensating change**, not an atomic rollback of the earlier event.

## 5. Revisions Can Differ Across Clients

A refresh event typically asks each client to read current configuration from Config Server. If clients point to a mutable branch such as `main`, each client may query at a slightly different moment:

1. Client A queries while `main` points to commit `abc`.
2. A new commit is merged, advancing the branch to `def`.
3. Client B queries moments later and receives commit `def`.

Two clients processing the exact same event can end up on different revisions. This is not necessarily a broker bug; it is a consequence of reading a moving Git reference at different points in time.

To reduce revision skew:

- Use protected release tags or immutable commit SHAs for rollouts requiring consistency.
- Record `label` and `version`/Git revision in each instance's logs or metadata.
- Emit refreshes only after Config Server can serve the intended revision.
- Avoid updating the branch while a critical refresh wave is underway.
- If a composite repository uses multiple Git repos, record revisions per source when the backend exposes that metadata.

Pinned labels help clients read the same configuration snapshot, yet still do not make runtime application simultaneous across all clients. That solves **identical content**, not **simultaneous commit to runtime**.

## 6. Event Destinations and Refresh Scope

Spring Cloud Bus supports publishing events to participating applications and can limit scope via destinations according to Bus routing rules. For example, the `busrefresh` endpoint can request refreshes for all clients or a matching group/destination.

Common endpoint example:

```bash
curl -X POST http://billing-api-1:8081/actuator/busrefresh
```

Endpoint names, exposure, and routing behavior depend on the Spring Cloud Bus version, Actuator, and destination configuration. Verify the endpoint is enabled, secured, and routed to the right application group. Do not assume emitting an event from one replica refreshes only that replica; the Bus is designed to distribute events via the broker according to the configured scope.

The broader the scope, the wider the blast radius of an event. For changes limited to a single service group, use a scoped destination if your architecture supports it, and verify which clients actually received the event.

## 7. Failures, Retries, and Message Delivery

Never assume every event is delivered exactly once and processed successfully exactly once. Delivery semantics depend on the broker, exchange/topic, queue/group, acknowledgements, retries, dead-letter settings, and consumer configuration. Moreover, an event may be delivered while client-side refresh logic fails.

Cases to account for:

| Scenario | Risk | Remediation |
| --- | --- | --- |
| Client offline when event is emitted | Instance may miss the event | Track instances, verify revisions, and have a refresh-on-return workflow |
| Consumer receives event but Config Server fails | `Environment` is not updated | Use bounded retries, backoff, and alert on refresh failures |
| Event is redelivered | Same request may be processed multiple times | Design idempotent refreshes; avoid unsafe business side effects in listeners |
| Multiple events arrive close together | Clients may refresh repeatedly or at varying times | Coalesce/throttle events in the pipeline where appropriate; use explicit revisions |
| One instance fails to rebind a bean | New `Environment` with stale runtime behavior | Inspect bean lifecycle, refresh scope, or trigger required restart |

Retries only improve recovery of failed attempts; they do not establish a shared transaction. Configure retry limits, backoff, timeouts, and alerts to prevent a thundering herd against Config Server when many clients recover at once.

## 8. How to Verify State After a Bus Refresh Wave

To know how far a change has propagated, monitor each instance rather than checking only the response from the event-publishing instance.

For each instance, record:

- Application name, instance ID, and destination.
- Event ID or correlation ID if tracked by the system.
- Event receipt timestamp and refresh start/finish timestamps.
- Loaded Config Server label and Git revision.
- Refresh outcome, count or list of changed keys if provided by endpoints.
- Readiness/health and any rebind or bean recreation errors.

You can query Config Server directly before emitting an event:

```bash
curl -sS "http://config-server:8888/billing-api/prod/release-2026"
```

Then inspect each client via logs, metrics, or secured Actuator endpoints. Never rely on a single HTTP 200 from `busrefresh` to conclude all instances updated. Endpoints like `env` or `configprops` aid diagnostics but can expose sensitive data; enable them only within appropriate network boundaries and access controls.

A rollout dashboard should show at least three states per instance: `pending`, `applied`, and `failed`. You can add `stale` when the running revision differs from the target revision. This status tracking is built by your monitoring/pipeline layer; the Bus does not provide an aggregated transaction status guaranteeing every client committed.

## 9. Safe Rollout Strategy for Configuration Changes

Because simultaneous updates do not happen, design configuration so old and new versions can coexist for a transition window.

### Step 1: Backward-Compatible Changes

When renaming properties or altering configuration structure, deploy application versions that understand both old and new formats first. Do not drop old keys while instances that only understand the old format are still running.

### Step 2: Publish a Configuration Snapshot

Merge and review changes, then create a tag or pinned commit label. Verify Config Server returns the expected revision and property sources.

### Step 3: Refresh by Group

If the change can be applied dynamically, emit the event to a canary/subset first. Check metrics, logs, readiness, and revision on that group before widening scope.

### Step 4: Verify Every Instance

Reconcile the list of active instances against the target revision. Offline instances must be handled when they return; do not count an instance as updated merely because the broker accepted an event.

### Step 5: Clean Up Legacy Configuration Later

Only after all instances run application versions supporting the new configuration should you remove legacy keys or switch fully to the new structure. A phased approach reduces the risk of part of the fleet failing to understand configuration during transition.

## 10. When Do You Need a Coordinator or Rollout Instead of Bus Refresh?

If business requirements demand all instances transition state under a strictly controlled protocol, the Bus alone is insufficient. You may need a control plane or deployment orchestrator managing stages:

1. **Prepare:** publish the new revision and instruct each instance to fetch/validate configuration without activating the new behavior yet.
2. **Report readiness:** each instance reports it read the right revision, passed validation, and is ready to switch.
3. **Activate:** once conditions are met, the control plane issues an activation command or rolls out new instances.
4. **Observe:** verify instances transitioned state and monitor business metrics.
5. **Compensate:** if errors occur, publish a recovery revision or roll back to a known-good deployment.

This protocol must be designed by your application; Spring Cloud Bus does not supply these prepare/commit phases out of the box. Even a coordinator cannot make every JVM flip in the exact same nanosecond over distributed networks and schedulers. The realistic goal is a **controlled activation gate**, limiting mixed-version windows and ensuring compatibility throughout the transition window.

For changes affecting data schemas, billing formulas, or inter-service protocols, a multi-step backward-compatible rollout is usually safer than expecting all clients to switch configuration simultaneously.

## 11. Example: Updating a Timeout Across Multiple Replicas

Suppose `billing-api` has three replicas A, B, and C. Current configuration is `connect-timeout: 3s`; the new value is `5s`.

| Point in Time | Replica A | Replica B | Replica C |
| --- | --- | --- | --- |
| Before event | 3s | 3s | 3s |
| Event emitted | Refreshing | Not yet received | Refreshing |
| Mid-rollout | 5s | 3s | 5s |
| After successful processing | 5s | 5s | 5s |

The mid-rollout mixed state is normal in a distributed model. If B misses the event because it was offline, the system must detect B is running an old revision and refresh or restart it upon return. If C fails to refresh, A and B do not automatically roll back to `3s`.

For a timeout, a brief mixed state is usually acceptable if the service and upstreams tolerate both values. For more sensitive changes, use canaries, rolling new instances, or a dedicated activation protocol.

## 12. Common Operational Errors

| Symptom | Possible Cause | Action |
| --- | --- | --- |
| Bus endpoint returns success yet one client unchanged | Client missed event, refresh errored, or bean ignored value | Inspect consumer logs, revision, and bean lifecycle on that client |
| Some instances run different revisions | Branch moved while clients fetched at different times | Use pinned tags/commits and compare `version` |
| Client receives event multiple times | Broker redelivery or multiple producers emitting events | Ensure idempotent handlers and govern publishing sources |
| Config Server has new commit yet client runs old config | Client did not refresh or fetch throttled by Git refresh policy | Inspect Config Server response, then refresh client |
| Instance restarts and reverts to old config | Deployment passes an old label or environment variable overrides | Check startup config, label, and property source precedence |
| A group of clients receives no events | Wrong destination, broker topology, or client not on Bus | Check destination, queue/topic, connections, and subscriptions |

## 13. Security and Scoping Event Blast Radius

Refresh events can cause many applications to reload configuration and alter runtime behavior. Therefore:

- Protect the `busrefresh` endpoint with authentication, authorization, and network restrictions.
- Allow only authorized pipelines or operators to emit events.
- Protect the broker with credentials, TLS, and ACLs on exchanges/topics/queues.
- Scope destinations by service group whenever appropriate.
- Never place secrets or sensitive configuration values in event payloads, logs, or metrics.
- Audit who emitted the event, target scope, target revision, and per-instance results.

Do not use the Bus as an arbitrary channel for business state commands. Refresh events should be purposeful, controlled, and traceable.

## 14. Pre-Refresh Checklist

- [ ] Git/config repository contains a reviewed, traceable revision.
- [ ] Config Server returns the expected application, profile, label, and target revision.
- [ ] Target instances/destinations that will receive the event are identified.
- [ ] Assessed whether mixed old/new state is safe during the transition window.
- [ ] Identified which beans are refreshable and which require a restart.
- [ ] Broker, endpoints, and event-publishing permissions are secured.
- [ ] Metrics/logs exist to confirm each instance receives and applies configuration.
- [ ] Retries/backoff for transient errors and handling for offline instances are in place.
- [ ] Plans exist for canary, rollout, rollback, or compensating changes.
- [ ] Rollout is closed only after every target instance is reconciled against the desired revision.

Spring Cloud Bus reduces manual per-instance refresh calls by distributing events over a broker. Yet each client still fetches configuration and applies changes according to its own lifecycle; there is no default transaction guaranteeing simultaneous updates, all-or-nothing execution, or automatic rollback. Safe design embraces eventual consistency, uses traceable revisions, tracks per-instance outcomes, and stages rollouts so old and new versions can coexist safely during transitions.
