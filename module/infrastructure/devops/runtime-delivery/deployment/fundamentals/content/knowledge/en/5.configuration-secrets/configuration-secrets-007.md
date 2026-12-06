# Configuration Changes: Restart Required or Dynamic Reload?

Configuration controls how an application behaves in a specific environment: which database it connects to, which external endpoint it calls, what timeout limits it enforces, which features are enabled, and at what level it logs. When configuration changes, the deployment team must decide whether the application can adopt the new values immediately at runtime or whether the process must be restarted.

There is no single answer for every type of configuration. Some values are read only once at startup; some can be reloaded while the application is running; others can be updated at the traffic-routing layer without touching the application process. Making the right choice depends on how the application reads configuration, how components consume those values, and the system's consistency requirements.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, understanding this boundary helps teams plan deployments, choose between rolling restarts and hot reloads, manage secret rotation, verify post-change behavior, and recover safely when a new configuration causes errors.

## 1. Configuration as Input Controlling Application Behavior

Configuration is the set of values used by an application or platform to adjust behavior without necessarily changing source code. Examples include:

- Addresses and ports of databases, brokers, or internal services.
- Endpoints of external providers.
- Database, queue, bucket, or schema names.
- Timeouts, retries, connection pools, and rate limits.
- Log levels, sampling rates, and observability retention periods.
- Enabled or disabled features.
- Routing rules, request size limits, or caching policies.

Configuration can be supplied via files, environment variables, command-line arguments, platform parameters, configuration services, or secret managers. Regardless of source, the application must have a mechanism to read, validate, and apply those values.

Configuration is normally separated from artifacts so the same artifact can run across multiple environments. An application image can be identical in staging and production, while database endpoints, credentials, replica counts, and timeout policies differ. Separating configuration keeps artifact promotion consistent while introducing dedicated requirements for configuration versioning and change control.

## 2. Classifying Configuration by How the Application Uses It

The most practical way to decide whether a restart is needed is to classify values by when and how the application reads them.

### 2.1. Startup-Only Configuration

Some values are read during process initialization and transformed into objects or resources that live for the entire process lifetime. Examples include:

- Configuration used to build a database connection pool.
- Listener addresses and ports bound by the server at startup.
- Providers or modules loaded into memory.
- Sizes of data structures allocated at initialization.
- Certificates or keys loaded into a TLS library during initialization.
- A fixed number of workers spawned when the process starts.

If the application lacks a mechanism to update these objects, changing an external file or environment variable does not automatically alter the running process's behavior. The process must be restarted or the instance replaced to read the new values.

### 2.2. Configuration Reloadable at Runtime

Some values are designed to be re-read or safely replaced while the application is running. Examples include:

- Adjustable log levels.
- Updatable routing rule lists.
- Feature flags distributed from a feature management system.
- Updatable business thresholds or limits.
- Reloadable IP lists or access policies.
- Replaceable filter rule sets or processing configurations.

This mechanism is commonly referred to as **dynamic configuration**, **hot reload**, or **runtime configuration update**. The application must actively support it: watch for changes, fetch the new configuration, validate it, construct new state, and switch to using the new values.

Merely editing a file on disk does not mean the application has loaded the new value. If the program reads the file only once at startup, the file changes on disk while the in-memory configuration keeps the old value.

### 2.3. Configuration Applied at the Platform Layer

Some changes are handled by proxies, load balancers, service meshes, ingress controllers, or orchestration platforms. Examples include:

- Shifting traffic weights across versions.
- Updating ingress routing rules.
- Scaling workload replica counts.
- Adjusting container resource limits.
- Changing platform-level network policies.

These changes may not require restarting the application, though they may require platform components to reload or reconcile their internal configuration. Identify clearly which component is responsible for applying the change.

### Initial Decision Table

| Configuration Type | Typical Usage Pattern | Typical Action Needed |
|---|---|---|
| Listener port, fixed startup worker count | Read at startup | Restart or replace instance |
| Database endpoint and pool sizing parameters | Used to build connections/pools | Restart or controlled pool replacement mechanism |
| Log level | Can be read from runtime state | Hot reload if supported by application |
| Feature flag | Retrieved from flag system or cache | Dynamic update by design |
| Ingress routing rules | Managed by controller or proxy | Reload/reconcile at the platform layer |
| Secrets used for clients or TLS contexts | Loaded into long-lived objects | Reload client/context or restart |
| Process environment variables | Usually read at process creation | Replace process to pick up new values |

This table serves as a guide. Exact behavior depends on the implementation, runtime, libraries, and platform in use.

## 3. Why Do Some Changes Require a Restart?

A restart creates a fresh process, allowing the application to re-read its entire configuration during initialization. This is simple and predictable when configuration governs resources or state created once.

For example, an application initializes a connection pool using a database endpoint and max connection count at startup. If the endpoint changes, existing connections still point to the old database. Updating a configuration file does not migrate open connections to the new endpoint. The application must close the old pool and create a new one, or restart to reinitialize everything cleanly.

A restart is usually appropriate when:

- Values are read only at startup.
- Changes affect sockets, listeners, workers, or fixed-initialization resources.
- Libraries do not support safe runtime state replacement.
- Runtime options or startup flags must change.
- No tested reload mechanism exists.
- A clean, consistent configuration state is desired from the start of a new instance's lifecycle.

Restarts also carry risks: serving instances may stop accepting requests, in-flight requests may be disrupted, long-lived connections close, and background tasks may be interrupted mid-flight. Consequently, production typically favors staggered instance replacement with readiness checks and traffic draining.

## 4. How Does Hot Reload Work?

Hot reload is the process by which an application adopts new configuration while its process continues running. To do this safely, the application needs a controlled update flow.

A typical workflow includes:

1. Detecting that configuration changed via a file watcher, event, polling, or API.
2. Reading the entire new configuration version.
3. Parsing and validating data types, required fields, bounds, and cross-field relationships.
4. Preparing new objects or resources based on the new configuration.
5. Verifying the new resources are usable.
6. Switching the application to the new configuration at a safe synchronization point.
7. Releasing old resources after in-flight requests using them finish.
8. Recording the configuration version and application outcome.

Diagram:

~~~mermaid
flowchart TD
    A["New version in config source"] --> B["App detects change"]
    B --> C["Read and parse config"]
    C --> D{"Config valid?"}
    D -->|No| E["Reject new config"]
    E --> F["Keep current config and alert"]
    D -->|Yes| G["Prepare new resources"]
    G --> H{"Resources ready?"}
    H -->|No| E
    H -->|Yes| I["Switch to new config"]
    I --> J["Monitor post-update behavior"]
    J --> K{"Behavior stable?"}
    K -->|No| L["Restore previous config version"]
    K -->|Yes| M["Record successful apply"]
~~~

Crucially, the application should apply configuration atomically at the state boundary it manages. Never let a single request read half old values and half new values when fields depend on one another. A common pattern is creating an immutable configuration object, validating it completely, and swapping the active reference in one synchronized operation.

### Example: Changing Log Level

Suppose an application logs at `INFO` and needs to be raised to `DEBUG` to investigate an incident. If the logging framework supports runtime level updates, the application can apply the new value without restarting.

However, after the investigation finishes, restore the log level to an appropriate baseline. Leaving `DEBUG` enabled too long can inflate log volume, drive up storage costs, or inadvertently log data that should not appear in logs. Dynamic updates still require access control, auditing, and explicit expiration windows.

## 5. Environment Variables Do Not Self-Update in Running Processes

Environment variables are commonly used to pass configuration into a process at launch. On many operating systems and runtimes, a process inherits its environment from its parent process at creation time. If an operator edits an environment variable in the deployment specification, the running process does not automatically receive the new value.

For example, a workload configured with:

~~~yaml
env:
  - name: PAYMENT_API_URL
    value: "https://sandbox.payment.example"
  - name: LOG_LEVEL
    value: "INFO"
~~~

When `LOG_LEVEL` is updated to `DEBUG` in the workload definition, a controller can create a new Pod or replace the container so a fresh process receives the value. The running container does not mutate its own environment.

If an application needs dynamic changes, it must read from a source that supports runtime updates—such as a configuration service, a mounted file with a re-read mechanism, or a configuration management API. Never assume modifying an environment variable in deployment config modifies existing processes' environments.

## 6. Configuration Files and Change-Watching Mechanisms

Configuration files can be read once at startup or re-read upon changes. If using hot reload, several edge cases must be handled:

- A file may be partially written while the application reads it.
- One update may modify multiple interrelated files.
- File watchers can emit duplicate events for a single update.
- Events can be missed or coalesced under high system load.
- Paths may be replaced via rename or symlink swaps.
- New configuration may be syntactically valid yet fail to reach target services.

A safe approach is writing configuration to a temporary file, verifying its contents, and then swapping the target file via an atomic rename on the same filesystem if supported by the platform. The application reads only complete files. For multiple coupled files, package them into an immutable directory or configuration version and switch a reference to the new version.

File watchers should be treated as change notifications rather than the sole guarantee. Applications can also re-read configuration periodically or compare versions/hashes to catch missed updates.

## 7. Configuration in Kubernetes: ConfigMap, Secret, and Rollouts

In Kubernetes, ConfigMaps typically store non-sensitive configuration; Secrets store sensitive data. Pods can consume them in several ways:

- Injecting values into environment variables.
- Mounting as files inside containers.
- Having the application query an external configuration service directly.

These mechanisms behave differently during updates.

### Environment Variables

When a ConfigMap or Secret populates container environment variables, updating the source object does not update the environment of running containers. New Pods must be created for processes to pick up new values. Teams typically update the Pod template or use a checksum/version annotation to trigger a rollout.

### Mounted Volumes

ConfigMaps and Secrets mounted as volumes are updated on the Pod's filesystem after a propagation delay governed by kubelet synchronization. The application adopts the new values only if it re-reads the files or runs an appropriate watcher. If the application reads files only once at startup, Pods still require a restart.

Volume mounts using **`subPath`** do not receive automatic updates from ConfigMaps or Secrets in the usual way. When using `subPath`, you must actively replace Pods or choose another delivery mechanism if updates are needed.

### Changing the Pod Template

When configuration is tied to the Pod template version, modifying the template triggers a Deployment rollout. A common pattern is placing a checksum of the configuration file into a Pod template annotation. When configuration content changes, the checksum changes and Kubernetes creates a new ReplicaSet.

Illustrative example:

~~~yaml
spec:
  template:
    metadata:
      annotations:
        config-revision: "sha256:example-revision"
~~~

The revision value above is illustrative only. This mechanism turns configuration updates into trackable rollout revisions in deployment history. Verify how your deployment tooling computes checksums and updates annotations.

Never assume every ConfigMap or Secret edit automatically restarts Pods. Verify both how the application consumes configuration and how the controller is triggered.

## 8. Secret Rotation and Resources Actively Using Secrets

Secrets are commonly used to build connections or clients—such as database pools, HTTP clients, TLS contexts, or token caches. When a secret changes, the new value may already exist in the secret store while the application continues using resources constructed with the old secret.

For instance, a database password is rotated. If the application reads the password only at startup to build its connection pool, updating the Secret does not alter authentication on existing connections. A procedure is required to create a new pool with the new credentials, shift traffic to the new pool, and close the old pool after in-flight requests complete.

A rotation workflow may look like:

1. Create the new credential on the target system while keeping the old credential active during a transition window if policy permits.
2. Update the secret store or configuration source.
3. Have the application pick up the new credential via hot reload or rollout.
4. Test new connections and verify business operations.
5. Monitor authentication errors and active connections using the old credential.
6. Revoke the old credential once consumers have migrated.
7. Record the timestamp, actor, and rotation outcome.

Never revoke the old credential before confirming that instances, background jobs, and workers have switched over. Conversely, do not leave the old credential active indefinitely. Overlap windows must be bounded and governed by security policy.

## 9. Consistency When Multiple Instances Receive Configuration

In a multi-replica system, configuration updates do not necessarily happen simultaneously across all instances. For seconds or minutes, some instances may run the old configuration while others run the new one.

This temporary skew is acceptable for settings like log levels, but dangerous for values that must stay uniform, such as:

- Schema or protocol versions shared among components.
- Pricing rules or transaction quotas.
- Rotated encryption keys or credentials.
- Routing configuration affecting processing order.
- Tightly coupled pairs of values that must change together.

Before deploying dynamic configuration, determine the required consistency model:

- **Eventual consistency:** instances may update at slightly different times but converge eventually. Suits settings not requiring instant synchronization.
- **Coordinated rollout:** update in waves, track versions per instance, and advance only when conditions hold.
- **Atomic switch:** a new configuration version is published and instances switch to it at a controlled synchronization point.
- **Version compatibility:** the application simultaneously supports both old and new configuration versions during the transition window.

Each instance should report the active configuration revision it is running. This exposes rollout progress and catches instances stuck on stale versions.

## 10. When to Choose Hot Reload, Restart, or Rolling Restart?

The decision should rest on application capabilities, blast radius, and operational requirements.

| Criterion | Hot Reload | Instance Restart | Rolling Restart |
|---|---|---|---|
| Process | Kept running | Recreated | Replaced sequentially across instances |
| Time to apply | Can be fast | After new process starts | Progressive across waves |
| Request disruption | Usually low if well designed | Possible if single instance | Can maintain service given sufficient capacity |
| Consistency | Can skew across instances | New instance gets new config | Controlled skew during rollout |
| Complexity | Higher in reload logic | Usually simple | Requires orchestration and readiness |
| Best suited for | Runtime values safely swappable | Startup config or fixed resources | Multi-replica production minimizing downtime |

### Choose Hot Reload When

- The application already supports reload and has been tested for it.
- Configuration does not require recreating processes or non-swappable runtime resources.
- New configuration can be validated before being applied.
- Versions can be tracked and rolled back.
- Brief update timing skew across instances is acceptable.

### Choose Restart When

- Values are read only at startup.
- Listeners, pools, or process-bound resources must be rebuilt.
- No reload mechanism exists or it is not trustworthy.
- Changes involve runtime options or initialization structures.

### Choose Rolling Restart When

- The application runs multiple replicas.
- New configuration must take effect while maintaining availability.
- Each new instance can be verified before replacing the next.
- The system has enough capacity to handle traffic during the rollout.

A rolling restart does not automatically guarantee zero downtime. If all instances share a database whose password just changed, or if versions are incompatible with the same schema, a rollout can break the entire flow. Evaluate dependencies before replacing instances.

## 11. Example: Changing a Database Endpoint in Production

Suppose an ordering service connects to database cluster A and needs to migrate to cluster B. The endpoint is provided via file or environment variable. The application builds its connection pool at startup and does not support dynamic pool replacement.

A controlled procedure might be:

1. Provision cluster B, synchronize data, and verify the schema.
2. Verify access permissions, networking, TLS, and read/write capability from the application environment.
3. Deploy the new configuration to a canary group of instances.
4. Launch new instances pointing to endpoint B; keep old instances connected to A during transition.
5. Verify readiness, representative queries, and controlled write operations.
6. Shift a portion of traffic to the new instances and monitor errors, latency, replication lag, or data discrepancies.
7. Gradually increase instances using B as metrics meet thresholds.
8. Decommission cluster A only after confirming no consumers remain and a recovery plan is approved.

In this example, changing a single configuration value involves far more than editing a URL. The team must manage data, open connections, permissions, traffic routing, and rollback paths. If both clusters accept writes during migration, synchronization and canonical source-of-truth rules must be designed upfront; never enable dual-write casually without consistency controls.

## 12. Validating and Verifying Configuration Before Applying

Incorrect configuration can cause startup failures or silent misbehavior. Before applying new configuration, check:

- File syntax and data formatting.
- Data types and required values.
- Valid ranges, such as positive timeouts and bounded limits.
- Cross-field relationships, such as min pool not exceeding max pool.
- Endpoints, hostnames, ports, and protocols.
- Credential authentication and access permissions.
- Compatibility between the new configuration and the application version.
- File permissions, secret read permissions, and certificate expiration dates.

Syntax checking alone does not prove configuration works. A URL can be well-formed while its hostname fails DNS resolution; a credential can exist while already revoked; a certificate can be syntactically valid while untrusted by the target environment.

Provide a **validate-only** mode or pre-publish validation step. For high-risk changes, spin up a canary instance or test environment with the new configuration to verify connectivity before broad rollout.

## 13. Monitoring Outcomes and Rolling Back Configuration

Every configuration change should record a revision, timestamp applied, instance scope, and verification outcome. When new configuration causes errors, the team must know which instances received that revision and whether reverting to the prior revision is safe.

Signals to monitor depend on the configuration type:

- Request error rates and business errors.
- Overall latency and per-dependency latency.
- Database connection counts, authentication errors, and connection pool exhaustion.
- Retry rates, timeouts, and open circuit breakers.
- Share of requests hitting the new endpoint or version.
- Readiness status and instance counts per config revision.
- Feature flag state changes and affected user cohorts.

A configuration rollback procedure may include:

1. Halting rollout expansion or stopping distribution of the new revision.
2. Identifying affected components and instances.
3. Restoring the previous configuration revision if it remains compatible.
4. Restarting or reloading instances if needed to apply the old values.
5. Verifying connectivity, readiness, and business flows.
6. Monitoring until errors drop and instances converge on the desired revision.
7. Recording root cause and preventive guardrails.

Old configuration is not always safe to restore. If old credentials were revoked or an old endpoint was decommissioned, rolling back to those values will worsen the outage. Rollback plans must account for dependency state.

## 14. Governing Configuration Changes Like a Release

Configuration can alter production behavior even when code and artifacts are unchanged. Critical configuration changes should therefore be managed like dedicated releases.

An appropriate workflow typically includes:

- **Versioning:** storing configuration as traceable revisions.
- **Review:** peer review of values and expected impact.
- **Access control:** restricting who can read, edit, and publish configuration.
- **Audit logging:** recording who changed what, when, and via which channel.
- **Validation:** checking syntax, values, relationships, and required connectivity.
- **Staged rollout:** applying to a canary or small group of instances first.
- **Monitoring:** watching metrics immediately after applying.
- **Rollback:** retaining the prior revision and knowing how to reapply it.

Never put plaintext secrets into audit logs or unprotected version control systems. Record secret names, secret versions, or safe fingerprints without exposing values.

### Distinguishing Configuration and Feature Flags

Feature flags are a form of runtime behavior control, but not all configuration should be managed as flags. Flags typically toggle a feature on/off or target user cohorts. Infrastructure configuration such as database endpoints, credentials, pool sizes, or TLS trust stores carry different lifecycles, risks, and validation needs.

A flag can be enabled for a user segment without restarting the application if the client supports dynamic updates. Connection pool configuration may require replacing resources or restarting. Teams must know which category of value is changing and apply the matching update mechanism.

## 15. Decision Checklist

Before changing a configuration setting, the deployment team should answer:

- Does the application read this value at startup or at runtime?
- If the configuration source changes, will the existing process see the new value?
- Does the application support hot reload with pre-apply validation?
- Does the new value require rebuilding pools, clients, listeners, or TLS contexts?
- Can multiple instances temporarily run two different revisions?
- Would temporary skew affect schemas, protocols, or business correctness?
- If using Kubernetes, is configuration passed via environment, volume, or `subPath`?
- Is a Pod rollout required for processes to receive the new configuration?
- Can the change be tested on a canary and verified via health checks or business transactions?
- Is the prior configuration still usable if a rollback is needed?
- Does secret rotation include an overlap plan and old-credential revocation?
- Who is authorized to publish changes and where are audit records stored?

A change should be considered complete only after verifying the application is actively running the new revision, operational metrics are within thresholds, and all targeted instances have reached the expected state.

## 16. Common Misconceptions

**"Editing the config file makes the application update automatically."** A file is only a data source. The application must re-read and apply the new value; if read only at startup, a restart is required.

**"Container environment variables update immediately when updating a Deployment."** Existing processes usually keep the environment received at launch. New processes or Pods must be created to pick up new values.

**"Hot reload is always safer than restart."** Reloading can create half-old, half-new states, replace resources out of order, or apply invalid configuration. It must be carefully engineered and tested.

**"Restarting all instances at once is the fastest approach."** Doing so drops capacity and causes downtime. With multiple replicas, a controlled rolling restart is usually better.

**"Updating a ConfigMap or Secret automatically restarts Pods."** Kubernetes updates mounted volume files through its sync loop, but does not force applications to re-read them; environment variables never change in running processes. Trigger rollouts or reloads explicitly.

**"Rolling back configuration just means restoring the old file."** The application may need a reload or restart, and dependent systems may have changed. Verify the full state after restoring.

## 17. Connecting Configuration Changes to the Deployment Lifecycle

Choosing between hot reload and restart is part of deployment planning. It affects rollout order, readiness, traffic routing, cross-version compatibility, and recovery procedures.

For simple runtime settings, hot reload allows fast updates without changing artifacts. For resource-initializing or startup-only settings, a controlled restart ensures new processes receive a clean, complete state. In multi-replica production environments, rolling restarts or staged rollouts limit blast radius and permit wave-by-wave verification.

Whichever mechanism is chosen, treat configuration as a versioned input: validate before applying, record revisions, track updated instances, verify post-change behavior, and keep a viable rollback path. This keeps configuration and secret changes a controlled part of CI/CD and post-release operations.
