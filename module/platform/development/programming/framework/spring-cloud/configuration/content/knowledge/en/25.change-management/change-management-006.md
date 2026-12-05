# Pilot Rollout on a Subset of Clients Before Expanding

A centralized configuration change can affect multiple Spring Boot applications and multiple replicas simultaneously. Rolling out immediately to all clients risks spreading an error in a value such as a database endpoint, timeout, pool size, or feature flag before operations can detect it. A safer approach is a **phased rollout**, starting with a small subset of clients, observing the results, and only then expanding.

In this workflow, the initial test group is called a *pilot* or *canary*. Config Server still serves configuration by application, profile, and label; operators control which clients use the candidate configuration version and which continue using the stable version. Spring Cloud Bus can deliver refresh events to specific instance groups, while changes requiring a restart are deployed via controlled rollouts.

## 1. Why roll out to a subset of clients?

Suppose `orders-service` runs 20 replicas in production. A change that increases connection pool size or switches the database endpoint affects all replicas. If the new configuration is wrong, the entire service can lose connectivity at once.

Rolling out by cohort helps:

- Limit initial blast radius if the configuration contains an error.
- Observe real behavior on a small fraction of production traffic before expanding.
- Compare metrics between the cohort using the new configuration and the cohort keeping the old configuration.
- Verify runtime behavior, refresh, and restart under real conditions.
- Halt the rollout before errors spread across the entire service.
- Maintain a clear rollback point using a label, commit, or deployment revision.

Canarying does not replace pre-release review and testing. It is an additional verification layer after changes have already passed review, validation, and mandatory checks.

## 2. Defining the pilot cohort and change scope

Before creating a pilot group, determine precisely:

1. Which applications are affected?
2. Which profile receives the change, e.g., `staging` or `prod`?
3. Which label/branch/commit holds the candidate configuration?
4. Which clients will use the new configuration and which will keep the stable configuration?
5. Which properties change and which beans/resources consume them?
6. Does the change require a refresh or a restart?
7. Which metrics, logs, and health checks decide whether to proceed or stop the rollout?

The pilot group should be small enough to limit risk while representative enough of real traffic, topology, and dependencies. For a multi-replica service, you can start with one replica or a dedicated workload. For multi-region systems, pick one region or an independently observable instance group.

Do not select the pilot purely based on arbitrary instance order. Use stable identification such as Kubernetes labels, a dedicated deployment, instance groups, service tags, or a managed list of Bus IDs.

## 3. Separating stable and candidate configuration with Git labels

Spring Cloud Config lets clients request configuration by application, profile, and label. With a Git backend, a label is typically a branch, tag, or commit. Two labels can separate cohorts:

- `release-stable`: version already accepted for the majority of clients.
- `release-canary`: candidate version intended for the pilot group.

Repository example:

```text
config-repo
├── application.yml
├── orders-service.yml
└── orders-service-prod.yml

release-stable  -> verified commit
release-canary  -> commit containing change under test
```

Pilot clients can be configured to use the candidate label:

```yaml
spring:
  application:
    name: orders-service
  config:
    import: "configserver:https://config.internal"
  cloud:
    config:
      label: release-canary
```

Remaining clients continue using the stable label:

```yaml
spring:
  application:
    name: orders-service
  config:
    import: "configserver:https://config.internal"
  cloud:
    config:
      label: release-stable
```

Verify exact properties and label loading behavior against your Spring Cloud Config version. In deployment environments, the label can be passed via an environment variable:

```bash
SPRING_CLOUD_CONFIG_LABEL=release-canary
```

A label is a configuration request selector, not an authorization mechanism. Config Server must still authenticate clients and restrict which labels each workload is permitted to read.

### Using immutable tags or commits for releases

A branch like `release-canary` can move when new commits arrive. While convenient during experimentation, this makes results hard to reproduce if the branch changes between client fetches.

When pinning a reviewed candidate, use a tag or commit SHA:

```yaml
spring:
  cloud:
    config:
      label: config-candidate-2026-11-27
```

Release tags should be managed as immutable artifacts under repository policy. Recording the commit SHA returned by Config Server identifies the exact version the pilot cohort is running.

## 4. Choosing how to isolate the pilot cohort

There are several ways to separate the pilot from the rest:

| Approach | How it works | When appropriate |
|---|---|---|
| Dedicated deployment | Create a canary deployment/replica with its own label configuration. | Kubernetes or platforms supporting multiple deployments per service. |
| Instance group | Assign a pool of VMs/containers to the pilot cohort. | Systems with instance groups and pool-based rollouts. |
| Separate config label | Pilot uses the candidate label; others use the stable label. | Need exact control over configuration revisions. |
| Bus destination | Send refresh events only to Bus IDs belonging to the pilot cohort. | Clients share a Bus and have explicit routable IDs. |
| Direct refresh endpoint | Call refresh on individual pilot instances. | Very small pilot group or strict per-node control needed. |

Approaches can be combined. For instance, a dedicated deployment defines the pilot cohort, a dedicated label selects the configuration revision, and a Bus destination scopes refreshes to instances in that deployment.

Do not change `spring.application.name` solely to segment groups if that causes Config Server to resolve a different application context. Keep the application name faithful to the service; use deployment metadata, labels, or Bus IDs to identify cohorts.

## 5. Using Spring Cloud Bus to refresh a targeted group

When clients participate in Spring Cloud Bus, refresh events can be broadcast through the broker to multiple nodes. General endpoint:

```bash
curl -X POST https://config.internal/actuator/busrefresh
```

The command above broadcasts a refresh event to matching nodes on the Bus. To refresh only a subset, use a Bus destination:

```bash
curl -X POST \
  https://config.internal/actuator/busrefresh/orders-service:canary-**
```

The destination is matched against each node's `spring.cloud.bus.id`. The pattern above is illustrative only; check actual IDs and pattern syntax for your Spring Cloud Bus version. Do not assume `spring.application.name` alone is enough to distinguish a pilot replica from other replicas.

A Bus ID configuration can include cohort metadata:

```yaml
spring:
  application:
    name: orders-service
  cloud:
    bus:
      id: orders-service:${DEPLOYMENT_GROUP:stable}:${INSTANCE_ID:local}
      destination: springCloudBus
```

Every instance needs a unique Bus ID. If the pattern fails to match the ID, clients will miss the event; if the pattern is too broad, non-pilot clients may also refresh.

Before using targeted refresh in production, inspect event-receipt logs on the pilot and at least one stable instance to confirm only the intended group received the event. Secure Bus endpoints with authentication, authorization, and administrative network restrictions.

## 6. Distinguishing configuration refresh from rollout/restart

Not every change can be applied through a refresh event:

| Change type | Typical application method | Notes |
|---|---|---|
| Runtime values read dynamically by beans | Refresh or Bus refresh | Verify beans actually read the new value. |
| Beans in `@RefreshScope` | Refresh invalidates target; new target created on access | Check lifecycle and resources of the old target. |
| `server.port` or already-bound listeners | Restart/rollout | Refresh does not automatically rebind sockets. |
| `@ConditionalOnProperty` and auto-configuration | Application context restart | Conditions are not re-evaluated by refresh alone. |
| JDBC URLs, connection pools, broker clients | Usually restart or specialized resource recreation | Handle active connections and rollback cleanly. |

For startup-only changes, the pilot must be a small rollout: start new instances with the candidate label/config, wait for readiness, shift a portion of traffic, and observe. Do not treat `busrefresh` as proof that server ports, bean graphs, or connection pools have been recreated.

## 7. Phased rollout workflow

A typical plan may include the following phases:

| Phase | Illustrative scope | Advancement criteria |
|---|---|---|
| Preparation | CI, staging, and integration tests | Syntax, contract, security, and smoke tests pass. |
| Canary | 1 instance or ~1–5% of traffic | No critical errors; metrics stay within thresholds. |
| Small expansion | 5–10% or next instance group | Stable results over the defined observation window. |
| Medium expansion | 25–50% | No upward trend in errors/latency or dependency degradation. |
| Completion | 100% of target clients | All cohorts confirm expected revision and healthy status. |

Percentages above are illustrative only. Pilot size and observation duration should be based on traffic, replica count, service criticality, and rollback capability.

```mermaid
flowchart TD
    A[Review and validate candidate] --> B[Deploy to pilot cohort]
    B --> C[Refresh or restart pilot]
    C --> D[Observe health, errors and latency]
    D --> E{Within acceptance criteria?}
    E -->|No| R[Stop rollout and rollback pilot]
    E -->|Yes| F[Expand to next cohort]
    F --> G{All cohorts stable?}
    G -->|No| D
    G -->|Yes| H[Promote candidate to stable]
    H --> I[Verify all clients and record release]
```

Do not advance to the next batch simply because a timer expired. Metrics and an accountable owner must confirm the outcome.

## 8. Monitoring during the pilot

Select metrics according to the type of configuration changed. For example:

- **Application:** request rate, error rate, p95/p99 latency, exception count, and restart count.
- **Database:** connection count, pool utilization, connection timeouts, query latency, and transaction failures.
- **Messaging:** consumer lag, publish/consume errors, reconnects, and message processing latency.
- **Infrastructure:** CPU, memory, thread pools, file descriptors, and network connections.
- **Configuration:** application/profile/label, Git commit SHA, fetch timestamp, count of successfully refreshed clients, and count of clients still on the old revision.

Compare the pilot against the stable group over the same time window. If both groups face shared load shifts or dependency fluctuations, account for background factors before concluding the configuration change is the root cause.

### Example acceptance criteria

An operations team may set illustrative criteria such as:

- Error rate does not increase beyond the agreed threshold over baseline.
- p95 latency stays within SLO or allowed regression threshold.
- No new database/broker connection errors appear.
- Readiness and health checks remain stable.
- No crash loops, abnormal restarts, or noticeable memory growth.
- Config Server returns the expected label/commit and pilot clients have applied the new values.

Specific thresholds must come from each service's SLOs and baseline, not a single generic number across all applications.

## 9. Stop conditions and rollback

Pre-define signals that force the rollout to stop:

- Error rate exceeds threshold or critical business errors occur.
- Latency breaches SLO during the observation window.
- Database pools saturate, connection timeouts rise, or transaction failures appear.
- Broker lag grows rapidly or consumers fail to process messages.
- New instances fail readiness or restart repeatedly.
- Clients receive the wrong application/profile/label or some clients run inconsistent revisions.
- Secrets, access permissions, or security endpoints are misconfigured.

When a stop signal triggers:

1. Stop expanding to the next cohort.
2. Record timestamp, commit, label, and affected client group.
3. Switch the pilot back to the stable label/revision or revert the change.
4. Trigger refresh or restart so the pilot actually loads the rollback configuration.
5. Verify health, traffic, and metrics return to baseline.
6. Preserve evidence for root-cause analysis before retrying.

Rolling back configuration is not just moving a branch. Running clients may hold old values in `Environment` or already-created resources. Verify Config Server serves the rollback revision and clients have applied it.

## 10. Promoting the candidate to stable

Once the pilot and expansion waves pass criteria, the candidate can be promoted. How promotion works depends on your Git strategy:

- Merge the tested commit into the stable branch.
- Create a release tag pointing to the exact candidate commit.
- Update deployment manifests so subsequent clients use the new label.
- Record the commit SHA, application, profile, and verified client group.

If using a movable stable branch, ensure the promoted commit is the exact commit tested in the pilot. Do not recreate the change by manually copying YAML lines, as untested differences could be introduced.

After promotion, update the stable group in waves. If clients pin labels at startup, changing labels may require a rollout/restart so clients request configuration under the new label. Do not assume a routine refresh automatically changes the selector label used during Config Data loading.

## 11. Example pilot plan for orders-service

Suppose `app.payment.timeout` must change from `5s` to `3s`:

```yaml
app:
  payment:
    timeout: 3s
```

A plan could look like this:

1. Create a candidate commit on branch/label `release-canary`.
2. Deploy one replica of `orders-service` with `SPRING_CLOUD_CONFIG_LABEL=release-canary` and a Bus ID carrying cohort `canary`.
3. Keep remaining replicas on `release-stable`.
4. Verify Config Server returns the expected `label` and `version` for the pilot.
5. If the bean reads timeout at runtime, send a targeted refresh to the pilot; if captured at startup, restart the pilot.
6. Monitor payment timeouts, error rates, latency, and downstream health.
7. If stable, promote the exact candidate commit to stable and expand the rollout.
8. On failure, switch the pilot back to the stable label/revision, refresh or restart, and verify.

This example assumes the application can safely run replicas on different labels concurrently. Confirm replicas remain compatible when processing shared data and traffic; if schema or protocol changes are incompatible, plan an ordered migration.

## 12. Risks when multiple cohorts use different configurations

Canarying creates a period where multiple configuration versions run side by side. This can be safe for compatible timeout or feature-flag changes, yet dangerous for schema, protocol, or shared-data changes.

Risks to evaluate:

- **Backward compatibility:** new and old versions may read/write shared data concurrently during rollout.
- **Shared resources:** two cohorts connect to the same database/broker using different pool or protocol settings.
- **Cross-service contract:** service A already uses a new endpoint while service B is not yet updated.
- **Secret rotation:** old credentials may be revoked before all cohorts migrate to new credentials.
- **Configuration drift:** a cohort misses an event or stays on an older label/commit.
- **Rollback compatibility:** will the old configuration version still work with data or resources that have already changed?

For incompatible changes, split into multiple steps: prepare infrastructure compatible with both versions, roll out clients, verify, and only then remove old configuration. Do not use canary refresh as a substitute for ordered migration workflows.

## 13. Recording and auditing each rollout wave

Every rollout wave should record:

- Approved PR and commit SHA.
- Config Server label and returned `version`.
- Application/profile and cohort list.
- Instance/Bus IDs that received the refresh event.
- Start time, end time, and verifier.
- Before/after metrics and health check outcomes.
- Reason to proceed, halt, or roll back.
- Final stable revision after promotion.

This information answers "which client is running which configuration?" during an incident. Never record plaintext secrets, tokens, or entire Environments containing sensitive data in audit logs.

## 14. Summary

- Rolling out to a subset of clients limits blast radius and validates configuration on real traffic before expanding.
- Identify the pilot cohort deterministically using deployment metadata, instance groups, or Bus IDs—never arbitrarily.
- Use Git labels/branches/tags to separate stable and candidate configuration; prefer immutable commit SHAs or tags for tested candidates.
- Spring Cloud Bus supports targeted refreshes by destination, but patterns must match actual Bus IDs and be tested beforehand.
- Distinguish runtime refresh from restart/rollout for startup-only changes.
- Expand in waves based on metrics, health, and predefined acceptance criteria.
- Stop rollout when thresholds breach; rollback must ensure clients actually fetch and apply the stable revision.
- When multiple cohorts run in parallel, evaluate data, protocol, secret, and rollback compatibility.
- Record commits, labels, cohorts, outcomes, and approvers to maintain traceability of active configuration.
