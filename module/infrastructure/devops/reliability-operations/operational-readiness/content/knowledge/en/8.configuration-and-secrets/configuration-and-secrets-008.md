# Identifying Runtime-Dynamic vs. Restart-Required Parameters

A production service typically has many parameters controlling behavior: dependency endpoints, timeouts, connection limits, log levels, feature flags, retry thresholds, cache sizes, listening ports, and authentication credentials. Some parameters can be changed while the process is running; some are read only at startup; some can be updated at the config source yet take effect only after an application reload or restart. Without clearly distinguishing these cases, changes may have no effect, apply to only a subset of replicas, or cause unexpected outages.

Within **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, configuration and secrets management is part of safe operations. This lesson explains how to classify parameters by consumption lifecycle, determine actual update mechanics, manage configuration source precedence, verify changes across multiple replicas, handle secret rotation, and assemble evidence for Operational Readiness Review (ORR). The goal is for operations teams to know which parameters can be adjusted immediately, which require reloads/restarts, who holds change authority, and how to verify the system adopted the intended values.

## 1. Why classify configuration parameters?

Not every configuration change applies the same way. Examples:

- Changing the log level from `INFO` to `DEBUG` may be supported live via an administrative API.
- Toggling a feature flag may be distributed via a config service and applied without restarting.
- Changing container environment variables typically requires creating new containers/pods because the current process inherited its environment at launch time.
- Changing listening ports or JVM heap sizes typically requires restarting the process.
- Replacing a certificate in a secret store takes effect only if the proxy/application re-reads the certificate and reloads its TLS context.

A new value appearing in Git, a ConfigMap, or a secret manager does not mean the running process uses it. Distinguish at least four states:

1. **Stored:** the configuration source holds the new value.
2. **Delivered:** the new value reached the host, container, pod, or consuming agent.
3. **Loaded:** the application read and accepted the new value.
4. **Effective:** runtime behavior genuinely reflects the new value.

```mermaid
flowchart LR
    A[Config source updated] --> B[Delivered to workload]
    B --> C{Apply mechanism?}
    C -->|Hot reload| D[Application loads directly]
    C -->|Controlled refresh| E[Refresh component/context]
    C -->|Startup-only| F[Rolling restart / recreate]
    D --> G[Verify effective value]
    E --> G
    F --> G
    G --> H{Correct behavior across all replicas?}
    H -->|Yes| I[Close change and archive evidence]
    H -->|No| J[Rollback or continue remediation]
```

The most critical requirement is knowing how the application actually consumes configuration. Never infer hot-reload capability merely because a value lives in a YAML file, environment variable, or secret store.

## 2. Three parameter groups by apply behavior

### 2.1. Runtime-dynamic: changeable while running

Runtime-dynamic parameters are designed to update while the process operates. Mechanics include reading from a config service per request, receiving change events, watching files, calling admin APIs, or updating thread-safe in-memory structures.

Common examples:

- Feature flags or rollout percentages.
- Log levels for a package/component.
- Business thresholds or routing rules built for live updates.
- Certain timeouts, retry limits, or rate limits with safe update APIs.
- Certain cache parameters if the cache implementation supports tuning.

Runtime-dynamic does not mean updates are always instant or risk-free. Understand propagation latency, invalid-value handling, update atomicity, and cross-replica synchronization.

### 2.2. Refresh/reload-required: requires reloading components or configuration

This group does not necessarily require restarting the entire process, yet requires an application- or platform-supported reload or refresh operation. Examples:

- Reloading reverse proxy or web server configuration.
- Reloading TLS certificates/trust bundles when runtime reload is supported.
- Updating logging configuration via a management interface.
- Refreshing certain beans, connection factories, or dynamically configured clients.
- Reloading routing tables, policies, or endpoint lists from config sources.

Pinpoint the exact reload scope: one listener, one client, one component, or the entire application context. A refresh can drop connection pools, recreate clients, or cause brief disruption. Test behavior and impact before adding it to runbooks.

### 2.3. Startup-only: requires restarting the process or workload

Startup-only parameters are read at process launch and lack safe live-update mechanisms. Config source edits take effect only on newly started processes.

Common examples:

- Environment variables read by processes at startup.
- JVM startup options like heap size or GC flags.
- Bind/listen ports, bind addresses, or initial socket configs.
- Thread pool settings, native libraries, or runtime subsystems initialized once.
- Bootstrap parameters selecting startup profiles, modules, or providers.
- Pod volume mounts, service accounts, or security contexts.

Startup-only changes typically require recreating containers/pods or performing rolling restarts. Across multiple traffic-serving replicas, ensure readiness probes, spare capacity, disruption budgets, and rollback procedures prevent outages.

### 2.4. Comparison table

| Group | When does it take effect? | Typical required action | Verification questions |
|---|---|---|---|
| Runtime-dynamic | Once the application receives and applies the update | Push event, polling, admin API, or watcher | Which replicas received it? Where is the effective value observed? |
| Refresh/reload-required | Once the component or config is reloaded | Reload, context refresh, listener/client update | Does reloading recreate resources or cause brief drops? |
| Startup-only | When new processes/workloads launch | Restart, recreate, or rolling deployment | Are capacity and readiness sufficient for safe process replacement? |
| Cannot change safely while serving | Effective only after migration or architectural change | Maintenance window, migration, staged rollout | Are backward compatibility, backups, and recovery plans ready? |

Some parameters fall into different groups depending on framework, library, and integration design. For instance, database connection pool size can adjust dynamically if the pool supports resizing, whereas changing the database endpoint may require recreating the connection factory or restarting the app. Base classification on the service's actual implementation.

## 3. Classifying by consumption behavior, not just format

Storage format does not dictate when a parameter takes effect. The exact same `DATABASE_URL` could be read from an environment variable at startup, from a watched file, or from a config service when opening new connections. Those three behaviors differ significantly.

| Source / delivery method | Common behavior | What to verify |
|---|---|---|
| Environment variable | Processes normally capture values at launch | Updating workload env typically requires process recreate/restart |
| Command-line argument | Received by process at startup | Changing arguments requires launching a new process |
| Config file | May be read once or watched for edits | Does the app have a watcher/reload? Do mounted files update? |
| Kubernetes ConfigMap via env | Values injected into container env on creation | Only new pods receive updated env values |
| Kubernetes ConfigMap volume | Volume contents update via eventual propagation | Does the app re-read files? Using `subPath` may block automatic updates |
| Kubernetes Secret volume | Similar to ConfigMap volume, holding sensitive data | How is the secret mounted, does the app reload, and are contents protected? |
| Kubernetes Secret via env | Process receives values on container start | New containers/pods needed for processes to see new values |
| Central config service | Can push events or rely on client polling | Caching, latency, fallback, auth, and config service outage behavior |
| Feature flag service | Typically designed for runtime changes | SDK cache, refresh intervals, consistency, and safe fallback defaults |
| Secret manager / vault | Can issue dynamic secrets, leases, or new versions | Do workloads fetch new versions, renew leases, and reload clients? |
| Database-backed config | Read per request or cached in process | Cache invalidation, transactions, and cross-replica consistency |

### 3.1. Environment variables do not self-update in running processes

Environment variables are part of the process environment created at launch. Editing values in manifests, deployment specs, or container runtime configs does not update existing processes. Platforms typically must launch new containers/pods to pass updated environments to processes.

Therefore, when changing `LOG_LEVEL`, `DATABASE_URL`, or `HTTP_PORT` via environment variables, verify whether the application has a separate runtime update mechanism. If not, plan restarts/recreates and monitor rollout.

### 3.2. File mounts and watchers

A config file may update on the filesystem while the application reads it only once at startup. In that case, the updated file alters nothing until the app reloads or restarts.

On Kubernetes, volume-mounted ConfigMaps/Secrets update after a propagation delay; updates are not instantaneous. Mounting with `subPath` behaves differently and typically prevents automatic volume updates. Even when files change on disk, the application still needs a watcher or reload mechanism to load new values.

### 3.3. Refresh APIs do not necessarily refresh every parameter

A framework may expose a refresh endpoint or API, yet only properly integrated components pick up new values. Objects constructed from startup configuration may retain old values. Refreshing may rebuild components while existing open connections continue using prior configurations.

When relying on refresh mechanisms, confirm which parameters are supported, bean/component scopes, endpoint access protections, audit logs, and how to inspect effective values. Never expose administrative refresh endpoints to untrusted networks.

## 4. Common parameter types and classification

The table below provides initial guidance. Final classification must rely on the specific application, framework, libraries, and runtime in use.

| Parameter | Typical group | Rationale / points to verify |
|---|---|---|
| Feature flags | Runtime-dynamic | SDKs usually support refresh/polling; check caches and fallbacks |
| Log levels | Runtime-dynamic or reload | May have management API or require logger config reload |
| Request timeouts | Runtime-dynamic or reload | Changeable live only if client/server supports updating timeouts post-creation |
| Retry counts/backoff | Runtime-dynamic or reload | Ensure new policy cannot trigger retry storms |
| Rate limit thresholds | Runtime-dynamic | Require atomic updates and sync across replicas/gateways |
| Cache TTL | Runtime-dynamic or reload | Implementation may allow TTL updates; old entries may keep prior expiry |
| Cache size | Reload or startup-only | Depends on structure allocation and memory bounds |
| Database pool size | Runtime-dynamic or reload | Pools may support resizing; control aggregate connections to database |
| Database host/port | Reload or startup-only | Connection factories/pools need recreation; handle existing connections |
| Database credentials | Secret rotation + reload | Drivers/pools may hold connections authenticated with old credentials |
| HTTP listen port | Startup-only | Listening sockets bind at startup |
| JVM heap size | Startup-only | JVM allocates heap at process launch |
| JVM system properties | Usually startup-only | Many libraries read once during class or component initialization |
| Thread pool size | Runtime-dynamic or startup-only | Depends on whether executor supports safe resizing |
| TLS certificates | Runtime reload or restart | Proxies/servers must reload key pairs and TLS contexts |
| Trust bundles | Runtime reload or restart | Client trust managers must read updated CA bundles |
| DNS resolver/search domains | Usually startup/OS-level or reload | Depends on resolver, libc, runtime, and DNS caching |
| Service account / workload identity bindings | Usually recreate or token refresh | Tokens and permissions have separate lifecycles; verify workload refresh mechanics |
| Volume mounts / security contexts | Startup-only | Part of container/pod sandbox configuration |
| Application profiles/modules | Usually startup-only | Dictates which components load at startup |

Never label a parameter "dynamic" solely because an admin UI lets you edit it. Verify whether the API modifies live serving components or merely persists a value for the next restart.

## 5. Building a configuration inventory

A configuration inventory lists operationally meaningful parameters so development and operations know where values come from, who owns them, how they update, and how they are verified. You do not need to list every library internal default; prioritize parameters impacting availability, latency, security, capacity, recovery, and diagnostics.

Each record should contain:

- **Key/name:** stable parameter name, excluding secret values.
- **Purpose:** affected behavior or components.
- **Source:** environment, config file, ConfigMap, secret manager, feature flag service, or CLI argument.
- **Scope:** service-wide, environment, region, tenant, replica, or component.
- **Owner:** person/team responsible for values and changes.
- **Sensitivity:** public, internal, confidential, or secret per organizational classification.
- **Apply mode:** runtime-dynamic, reload-required, startup-only, or migration-required.
- **Refresh mechanism:** watcher, polling, push event, API, reload signal, or restart.
- **Validation:** valid range, schema, constraints, and default values.
- **Dependencies:** affected components, connection pools, endpoints, or services.
- **Risk / impact:** impact if wrong, missing, or updated inconsistently.
- **Verification:** where to inspect effective values and behavioral checks.
- **Rollback:** restorable value or version, conditions, and owner.

### 5.1. Sample configuration inventory

| Key | Source | Apply mode | Owner | Validation / evidence |
|---|---|---|---|---|
| `checkout.feature.new-flow` | Feature flag service | Runtime-dynamic | Product/Checkout | SDK refresh status, effective flag per replica, synthetic journey |
| `checkout.log.level` | Config service | Runtime-dynamic | Operations | Allowed enum, management audit, post-change log sample |
| `payment.client.timeout` | Config file | Reload-required | Payments | Positive duration range, client config version, request trace |
| `database.url` | Secret/config manager | Reload/restart | Data platform | Endpoint allowlist, pool recreation test, connection health |
| `server.port` | Environment | Startup-only | Service owner | Deployment diff, new pod args/env, readiness and endpoint check |
| `jvm.maxHeap` | Container/JVM options | Startup-only | Runtime platform | Pod template, JVM startup logs/metrics, memory headroom |
| `payment.client.secret` | Secret manager | Rotation + reload | Security/Payments | Secret version, successful auth with new credential, old credential retired |

### 5.2. Sample metadata YAML

```yaml
configuration:
  key: payment.client.timeout
  description: Timeout for requests from checkout to payment provider
  source:
    type: central-config
    scope: production
  apply_mode: reload_required
  refresh:
    mechanism: recreate_http_client
    propagation_target: all_replicas
  validation:
    type: duration
    minimum: 100ms
    maximum: 5000ms
  owner: payments-platform
  sensitivity: internal
  verification:
    signal: config_version_metric
    behavior_test: payment_timeout_test
  rollback:
    previous_version: "config-revision-41"
```

This is illustrative metadata. Never store passwords, tokens, private keys, or secret values in the inventory. Bounds must reflect service requirements and real testing.

## 6. Precedence and effective configuration sources

An application may receive the same parameter from multiple sources: defaults in code, files, environment, CLI arguments, config services, or secret managers. Without explicit precedence rules, teams might edit one source while runtime picks up another.

An example precedence order might look like:

```text
Application defaults
        ↓ overridden by
Packaged configuration file
        ↓ overridden by
Environment-specific configuration
        ↓ overridden by
Environment variables / command-line arguments
        ↓ runtime-managed dynamic values (if designed)
```

Actual precedence depends on frameworks and applications; never assume the diagram above is universal. Configuration inventories must record the authoritative source per key and conflict resolution rules across sources.

Questions to answer:

- Which source is the source of truth?
- Where can defaults be overridden?
- Do environment variables override files?
- Are runtime dynamic values persisted or lost on restart?
- If the config service is unreachable, does the app use cache, defaults, or fail closed?
- Can you inspect which revision/version runtime currently uses?
- Who can edit each source and are changes audited?

A dynamic parameter may update in the config service while an in-process cache has not refreshed. In that state, the source changed yet runtime runs the stale revision. Expose config version or revision metrics/logs to verify per-replica state.

## 7. Designing safe runtime updates

A dynamic configuration mechanism needs a clear contract: format, validation, propagation, apply, acknowledgement, rollback, and observability.

### 7.1. Validate before applying

Reject new values if missing, wrong type, out of bounds, or violating cross-parameter constraints. For example, `retry.maxAttempts` bumped to 100 can cause amplification storms; `connectionPool.maxSize` raised too high can exhaust the database; `cache.maxEntries` inflated excessively can trigger memory pressure.

Validation should check:

- Data types and schemas.
- Min/max, enums, and formats.
- Cross-value constraints, e.g., total timeout exceeds step timeouts.
- Compatibility with application versions and dependencies.
- Security policy and sensitivity checks.
- Fallback rules if keys are missing or unreadable.

If validation fails, keep the previous effective configuration and raise an alert. Avoid partial config loads leaving related parameters inconsistent.

### 7.2. Atomic updates

When a group of parameters must change together, distribute them as one unified revision/version. Applications should validate the full revision first, then swap from the old snapshot to the new snapshot atomically or via an equivalent mechanism. This avoids replicas inadvertently combining new timeouts with old retry policies.

### 7.3. Propagation and acknowledgement

Across multiple replicas, track which revision each replica received and applied. Use metrics, logs carrying revision IDs, config agent statuses, or protected health/diagnostic endpoints. Never treat publishing an event as proof every process applied it.

Define propagation timeouts. If a replica misses an update, decide whether to roll back everything, drain that replica, retry distribution, or raise a finding. Behavior must match parameter criticality.

### 7.4. Scoped change rollouts

Prefer testing in a lower environment or small replica group before expanding. For feature flags, ramp user percentages gradually. For timeouts or retries, test on a canary and watch latency, error rates, and dependency load. For startup-only params, rolling restarts require capacity, readiness, and disruption budget checks.

### 7.5. Rollback

Every change needs a path back to the prior revision. Rollback must cover both the config source and runtime applications: reverting Git while the config service keeps the new value leaves the system un-reverted. For secret rotation, define the dual-credential overlap window and post-verification revocation of old credentials.

## 8. Safely changing restart-required parameters

When a parameter is startup-only, treat changing it as an application or workload rollout.

### 8.1. Before restarting

- Confirm the parameter is truly startup-only and identify affected processes/replicas.
- Verify the new configuration is validated and clearly versioned.
- Assess remaining capacity while stopping or replacing replicas sequentially.
- Check readiness/liveness/startup probes and warm-up durations.
- Check disruption budgets, autoscalers, and quota headroom.
- Confirm connection draining, in-flight requests, and shutdown hooks.
- Identify rollback version, timing, and accountable owner.

### 8.2. During restart

- Roll out via approved batches/canaries or rolling strategies.
- Watch ready replica counts, startup errors, restart counts, and startup durations.
- Verify new pods receive expected env/arguments/config revisions.
- Confirm traffic shifts to new replicas and old replicas drain cleanly.
- Monitor SLIs/SLOs, error rates, latency, saturation, and dependency connections.
- Halt rollout if defined abort conditions trigger.

### 8.3. After restart

- Confirm all relevant replicas run the intended version and configuration.
- Verify endpoints/ports, dependency connections, and secret access.
- Inspect startup logs or diagnostic signals to confirm loaded values.
- Run smoke tests or synthetic journeys.
- Update inventories, change records, and evidence registers.
- Close the change after observation windows and verification criteria pass.

Never restart all replicas simultaneously if the service requires high availability and lacks standby capacity. For singletons or stateful services, use dedicated maintenance, failover, or rolling plans.

## 9. Secrets and credentials have separate lifecycles

Secrets are sensitive data like passwords, API keys, database credentials, signing keys, certificate private keys, or tokens. Secrets are typically managed in secret managers/vaults or platform security systems. Runtime/restart classification still applies, alongside rotation mechanics and credential lifetimes.

| Secret type | Common update mechanics | What to verify |
|---|---|---|
| API token | Secret manager updates version; app re-reads or refreshes | New token is active; old token is revoked at the right time |
| Database password | Pools/clients may need reconnect or recreation | Do old connections stay alive, and do new connections auth with new credentials? |
| TLS certificate/key | Proxies/servers may reload or require restart | New certificate is served, key pair matches, and clients trust it |
| OAuth client secret | Client registrations/caches may need refresh | New tokens fetch cleanly and old token caches expire safely |
| Cloud workload credential | Tokens may auto-refresh via identity provider | Workload identity bindings and token refreshes work after policy updates |

Never log secret values into logs, inventories, tickets, or evidence packages. Store only secret references, versions, owners, rotation timestamps, and redacted verification results.

### 9.1. Overlap rotation

When dependencies support two active credentials concurrently, issue the new credential, update workloads, verify connections with the new credential, and then revoke the old credential. This reduces outage risk. However, overlap must be time-bounded and owned; never leave old credentials active indefinitely.

If only one credential is permitted, establish a maintenance/coordination plan or provider-supported cutover mechanism. Understand how connection pools and processes holding the old credential will behave.

### 9.2. Do not confuse secret distribution with secret adoption

The secret manager showing a new version does not prove workloads use it. Updated volume mounts do not prove the app re-read the file. Processes may cache credentials in memory or connection pools. Verify from live behavior: open fresh connections, invoke APIs, perform TLS handshakes, or read resources with the new credential.

## 10. Practical example: Checkout service

Suppose Checkout Service has the following parameters:

| Key | Value change | Classification | Application and verification method |
|---|---|---|---|
| `checkout.feature.new-flow` | Enable/disable new checkout flow | Runtime-dynamic | Feature flag SDK refresh; check revision and traffic share entering new flow |
| `checkout.log.level` | INFO/DEBUG | Runtime-dynamic or reload | Call management API/reload; verify new logs and DEBUG expiration |
| `payment.timeout` | 800 ms to 1,000 ms | Reload-required if HTTP client must be recreated | Recreate client or refresh component; monitor latency and timeouts |
| `payment.retry.max-attempts` | 2 to 3 | Runtime-dynamic if policy supports | Validate bounds; watch retry rate and Payment Service load |
| `database.url` | Switch database endpoint | Reload/restart | Recreate pool, verify connections and transactions; keep failback plan |
| `database.password` | New credential | Secret rotation + reconnect/reload | Update secret, open new connections, verify auth, then revoke old credential |
| `server.port` | 8080 to 8081 | Startup-only | Update pod template, rolling restart, check Service/Ingress and probes |
| `JAVA_TOOL_OPTIONS` | Increase `-Xmx` | Startup-only | Update deployment, batch restart, verify JVM memory and container limits |

### 10.1. A dynamic change

The Product Owner wants to enable `checkout.feature.new-flow` for 5% of traffic. The team confirms the flag targets the right environment, the SDK works, every replica holds the new revision, and metrics show traffic actually entering the new flow. If error rates or latency breach guardrails, the flag must toggle off rapidly. No restart is needed if the SDK supports runtime refresh and tests verify that behavior.

### 10.2. A reload-required change

The team increases `payment.timeout`. If the HTTP client is instantiated once at startup, updating the config source alone will not alter the live client's timeout. Invoke the supported client recreation/reload hook or execute a planned restart. Then inspect effective client version/timeout and monitor latency, timeout rates, and retry rates to avoid cascading effects.

### 10.3. A restart-required change

The team changes `server.port`. Running processes already bound the old socket; editing the Deployment's environment variables does not rebind sockets inside live processes. Roll out new pods, update Service/Ingress definitions if needed, verify probes, and ensure traffic shifts only once new listeners are ready.

## 11. Verifying effective configuration and observability

To confirm changes, monitor both configuration state and behavioral outcomes. Never log full configurations as doing so risks exposing secrets or sensitive data.

Useful signals:

- Active config revision/version applied per replica.
- Last update timestamp and refresh status.
- Replicas on the new revision / total replicas.
- Validation or reload failure counts.
- Propagation duration from source to runtime.
- Requests or sessions utilizing each feature flag/policy.
- Post-change behavior: latency, error rate, retry rate, saturation, connection failures.
- Active secret/certificate version, never displaying secret values.

Any diagnostic endpoint must require authentication/authorization and expose only essential metadata. Avoid providing APIs that dump all config values or secrets to unauthorized users.

### 11.1. Verifying across multiple replicas

In distributed services, checking a single pod is insufficient. Verify all replicas or use a principled sampling strategy spanning newly scaled replicas, other zones, and canaries. When revisions diverge, distinguish intentional rollout progression from propagation failures.

### 11.2. Monitoring post-change impact

A new value can load cleanly yet worsen system performance. For instance, raising retries can overload dependencies; lengthening cache TTLs can serve stale data longer; enabling DEBUG can spike I/O and expose sensitive details. Set guardrails and observation windows before closing changes.

## 12. Pre-production configuration change workflow

### Step 1: Identify key and owner

Consult the configuration inventory for purpose, source, scope, sensitivity, owner, and apply mode. If a key is unclassified, never assume it is dynamic; inspect code/runtime or ask the owner.

### Step 2: Confirm current value and authoritative source

Record the active revision, source of truth, pre-change value, and related overrides. Verify no higher-precedence source overrides the outcome.

### Step 3: Validate the new value

Check schemas, ranges, cross-parameter constraints, compatibility, and policies. For secrets, confirm versions and access rights without reading or logging secret values.

### Step 4: Select apply mode and rollout strategy

Pick hot reload, refresh, rolling restart, or maintenance/migration. Specify replicas/batches, capacity, readiness, draining, disruption budgets, and observation windows.

### Step 5: Define guardrails and rollback

State stop conditions, tracked metrics, rollback revision, secret/certificate recovery methods, and authorized personnel. Verify rollback genuinely reverts runtime rather than merely changing the source.

### Step 6: Execute within a small scope

Test in non-production or a suitable canary. For dynamic configs, track propagation and acknowledgement. For restart-required params, roll out in batches and wait for readiness before advancing.

### Step 7: Verify effective values

Inspect config revisions/versions across replicas, reload statuses, startup logs, or diagnostic signals. Then run smoke tests/synthetic journeys and examine SLIs, error rates, latency, saturation, and dependency health.

### Step 8: Expand, record, and hand over

Expand only when canaries stay within guardrails. Log the change record, evidence, executor, timestamps, outcomes, limits, and final revision. Update runbooks/inventories if apply modes or workflows changed.

## 13. Runbook when configuration fails to apply

When a change fails to take effect or replicas diverge, investigate in sequence:

1. Confirm the change was saved to the right source and right environment/scope.
2. Check precedence: is an environment variable, CLI argument, or another override winning?
3. Check whether config agents/volumes/secrets distributed the new version.
4. Check whether the process has a watcher/polling/refresh mechanism.
5. Check validation errors, schema mismatches, permissions, or network reachability to the config service.
6. Check whether refresh targeted the right component and reported acknowledgement.
7. If startup-only, verify new pod templates/processes launched and passed readiness.
8. Check runtime revisions and actual behavior, not just source files.
9. If propagation is inconsistent or behavior breaches guardrails, halt rollout and roll back per plan.

| Symptom | Possible cause | Evidence to inspect |
|---|---|---|
| File updated yet behavior unchanged | App reads only at startup or lacks a watcher | Apply mode, process start time, reload logs, and runtime value |
| Some replicas run stale values | Event/polling failed, caching, or incomplete rollout | Per-replica config revision, agent status, network/error logs |
| New value overridden | Higher-precedence source wins | Effective config source, env, CLI args, and overrides |
| Refresh reports success yet connections hit old endpoint | Client/pool retains old connections or objects | Connection pool state, active connection metadata, request traces |
| New pods fail to start | Bad config, missing secret, schema mismatch, or missing permissions | Redacted startup logs, events, validation results, and IAM |
| Latency/errors spike post-change | Unsuitable value or induced dependency load | SLIs, retry rates, saturation, dependency metrics, change timeline |
| Secret updated yet auth fails | Workload missed new version or old credential revoked prematurely | Secret version metadata, connection refreshes, provider audits |

Runbooks should never instruct on-call staff to print full environments or dump configs containing secrets. Rely on key names, revisions, metadata, and redacted logs.

## 14. Acceptance criteria for configuration and runtime parameters

| ID | Acceptance criterion | Evidence |
|---|---|---|
| CFG-INV-01 | Critical parameters have clear owners, sources, scopes, sensitivity, apply modes, and rollbacks | Reviewed configuration inventory |
| CFG-MODE-02 | Each key is classified by actual app behavior: dynamic, reload, or startup-only | Design docs, change tests, or runtime evidence |
| CFG-PROP-03 | Dynamic/reload configs propagate to all replicas within target times | Per-replica config revisions/acknowledgements and propagation metrics |
| CFG-VALID-04 | Invalid or out-of-range values are rejected, preserving safe effective config and firing alerts | Validation tests and redacted logs/alerts |
| CFG-RESTART-05 | Startup-only configs apply via rollout/restart with readiness, capacity, and rollback | Deployment records, pod startup evidence, and smoke tests |
| CFG-SECRET-06 | Secret rotation is verified via usage of the new version; secret values stay out of logs/evidence | Secret version metadata, passing auth tests, and audit records |
| CFG-OBS-07 | Effective revisions and post-change behavioral impacts are observable | Dashboards, diagnostic metadata, and SLIs |
| CFG-ROLLBACK-08 | Reverting to the previous revision succeeds and runtime genuinely returns to prior behavior | Rollback drill or tested change record |
| CFG-ACCESS-09 | Only authorized principals can edit sensitive configs or invoke refresh endpoints | IAM/policy reviews, access tests, and audit trails |

Criteria must match the exact target environment and version. A staging test can validate mechanics, yet if production uses a different config service, trust store, or policy, equivalent production evidence is required.

## 15. Common mistakes

**Assuming editing a ConfigMap updates the application.** ConfigMaps may update while processes neither re-read files nor refresh environments. Verify delivery, loading, and effective behavior.

**Assuming every file parameter is reloadable.** Applications may read files solely at startup. Verify watchers or reload APIs actually exist.

**Calling refresh endpoints without knowing scope.** Some components stay unrefreshed, some objects require recreation, and open connections keep old settings. Test critical keys individually.

**Ignoring precedence.** File edits lose to env/argument overrides. Identify sources of truth and effective sources.

**Inspecting only one replica.** Other replicas may miss events or run old revisions. Monitor all targets or apply controlled sampling.

**Restarting all replicas simultaneously.** Services lose capacity or suffer outages. Use suitable rollout strategies and wait for readiness.

**Increasing timeouts/retries without checking dependency impact.** Changes prolong connection holds and amplify load. Guard with SLIs and dependency metrics.

**Updating secrets without refreshing connections.** Processes or pools may retain old credentials. Verify fresh connections authenticate with new secret versions before revoking old credentials.

**Logging entire configurations for debugging.** Risks leaking passwords, tokens, or private keys. Log only keys/revisions/statuses and redact sensitive data.

**Lacking rollback.** When new values fail, teams do not know which source to revert or which runtime nodes hold stale state. Every change needs a rollback plan and verification method.

## 16. Pre-ORR practice checklist

- [ ] Critical parameters are in the configuration inventory with owners.
- [ ] Each key has a source of truth, scope, sensitivity, and precedence rules.
- [ ] Apply modes are verified via actual behavior, not merely file format.
- [ ] Runtime-dynamic configs have propagation, validation, acknowledgement, and rollback mechanics.
- [ ] Reload-required configs have verified reload scope, impact, and component load confirmation.
- [ ] Startup-only configs have rolling restart/recreate plans, capacity, readiness, and rollback.
- [ ] ConfigMaps/Secrets/env/file mounts are verified against how processes consume them.
- [ ] Config revisions/versions identify state across every replica.
- [ ] New values are validated and invalid values are safely rejected.
- [ ] Secret rotation has overlap/reconnect/reload plans without exposing secret values.
- [ ] Diagnostic/refresh endpoints are protected with appropriate permissions.
- [ ] Dashboards/alerts monitor propagation, reload failures, and SLI impact.
- [ ] Runbooks for unapplied configs have been reviewed or rehearsed.
- [ ] Rollback has been tested and confirmed to revert runtime to the prior revision.
- [ ] Evidence clearly notes environment, version, timestamp, owner, revision, and limits.

A service is configuration-ready when teams know when each parameter is consumed, how it can change, and how to verify effective adoption. For changes affecting availability, security, or capacity, follow controlled workflows, observe outcomes, and preserve evidence. This lets on-call engineers manage changes intentionally and avoid confusing stored config with actual service behavior.
