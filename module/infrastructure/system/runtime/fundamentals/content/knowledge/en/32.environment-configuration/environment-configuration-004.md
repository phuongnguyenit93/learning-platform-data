# Startup-Only Configuration and Runtime-Modifiable Configuration

A program needs configuration to know where to connect, how many workers to use, which features to enable, how to bound resources, and which error-handling policies to follow. Some values are read only when the program starts because they determine how the runtime or foundational resources are created. Other values can change while the program is running, such as log levels, feature flags, rate limit thresholds, or endpoint lists.

These two types of configuration have different lifecycles. **Startup configuration** is read and validated before initializing dependent components; after startup, components typically use a stable snapshot. **Dynamic configuration** can be updated while the runtime is operating, but requires mechanisms for validation, publishing new versions, synchronizing across components, and rolling back if a new configuration causes failures.

This lesson belongs to the **Environment Configuration** chapter of **RUNTIME_FUNDAMENTALS**. Here, runtime refers to the runtime of programs and software in general, not tied to a specific programming language. The principles apply to services, processes, workers, VMs, desktop applications, background jobs, and distributed systems; mechanisms for reading files, environment variables, reloading, and publishing configuration depend on the platform.

## 1. Configuration is an input controlling runtime behavior

Configuration describes the choices a program uses in a given environment:

- Addresses and connection details for dependencies.
- Number of workers, threads, or concurrency limits.
- Timeouts, deadlines, retries, and backoff.
- CPU, memory, queue, and connection pool limits.
- File paths, data directories, and log directories.
- Feature flags and feature availability levels.
- Authentication, authorization, and security policies.
- Alert thresholds, sampling, and telemetry.
- Operational modes such as development, test, staging, or production.

Code describes the capabilities and logic of the program; configuration chooses how those capabilities are applied in a specific environment. Separating configuration from code allows the same build to run across multiple environments without modifying source code.

### 1.1. Configuration is not runtime state

Configuration is intent or policy governing behavior. Runtime state is what is currently happening:

| Configuration | Runtime State |
| --- | --- |
| Worker limit = 16 | Currently 12 workers are running |
| Log level = INFO | Logger is currently processing an INFO record |
| Database endpoint = db-a | Connection pool currently holds 8 connections to db-a |
| Feature X enabled | Feature X has been used by a request |
| Request timeout = 2 seconds | Current request has spent 1.3 seconds |

Changing configuration does not necessarily alter every existing state immediately. For example, changing a database endpoint does not automatically migrate old connections; changing a worker limit does not necessarily abort active workers; changing a default timeout does not automatically alter the deadline of an already started request.

## 2. Startup configuration and dynamic configuration

The two configuration categories are distinguished by timing and applicability:

| Property | Startup Configuration | Dynamic Configuration |
| --- | --- | --- |
| Read timing | Before or during initialization | While runtime is operating |
| Purpose | Select topology and create base resources | Tune running behavior |
| Application | Typically applied before service readiness | Follows a publish/reload workflow |
| Stability | Typically unchanged over a process lifetime | Can change across versions |
| On error | Can cause startup to fail | Can be rejected while keeping the current version |
| Examples | Listen port, memory mode, worker topology | Log level, feature flags, rate limits |

This classification is by usage lifecycle, not by storage source. A value read from a file can still be dynamically reloaded; an environment variable is typically read by the process only at startup.

### 2.1. Startup-only does not mean the value cannot change anywhere

An operator can edit a config file on disk, but a running process typically does not alter the snapshot it already read. Changes only take effect when the process restarts or when a reload-capable component actively re-reads the file.

Conversely, dynamic config does not have to come from a remote config server. A file watcher or internal management API can also deliver runtime changes.

## 3. Why is a configuration snapshot needed at startup?

When a process starts, it typically performs several steps:

1. Read defaults and selected configuration sources.
2. Parse data.
3. Validate types, value ranges, and cross-field relationships.
4. Normalize paths, endpoints, and units.
5. Create an immutable configuration object or snapshot.
6. Initialize loggers, pools, listeners, workers, and dependencies from the snapshot.
7. Check health/readiness.
8. Begin accepting requests.

Snapshots help components initialize from the exact same set of values. If configuration changes between creating a database pool and a listener, a process can fall into a half-old, half-new state.

### 3.1. Validate before opening resources

Example configuration:

~~~
listen_port = 8080
worker_count = 16
request_timeout_ms = 2500
database_pool_size = 40
~~~

Before binding ports or creating workers, the runtime must verify:

- The port is within the valid range and not already in use.
- Worker count is greater than 0 and within capacity.
- Timeout is positive and not excessively large.
- Pool size does not exceed database quotas.
- Total workers and pools fit within the resource budget.

If configuration is invalid, startup should fail early with a message specifying the field and cause. Do not initialize partial resources and leave the process running in an unpredictable state.

### 3.2. Configurations have interdependencies

Individual fields can be valid on their own yet invalid in combination:

- Queue capacity vastly exceeds the memory budget.
- Worker count exceeds CPU quota.
- Total connection pools across all workers exceed the database quota.
- Downstream timeout exceeds the overall request deadline.
- TLS is mandatory yet the certificate path is empty.

Validation must check cross-field invariants, not just individual field types.

## 4. Configuration sources

Configuration can come from many sources:

- Default values packaged within the program.
- Configuration files on the filesystem.
- Environment variables.
- Command-line arguments.
- A secret manager.
- A config service or control plane.
- Container/VM metadata.
- Arguments provided by an operator or user.

An application can combine multiple sources. In that case, define clearly which source overrides which.

### 4.1. Precedence across sources

A common rule is:

1. Built-in defaults.
2. Shared configuration file.
3. Environment-specific file or profile.
4. Environment variables.
5. Command-line arguments.
6. Explicit override arguments passed directly at launch.

This is only an example; there is no universal ordering for every application. Documentation must publish precedence, object/list merge rules, and how deleted or unset values are represented.

### 4.2. Merging is not always a simple overwrite

For scalars, a higher-precedence source can replace the whole value. For maps/objects, a system can merge field-by-field. For lists, a system can replace the whole list, append elements, or merge by key.

If semantics are unclear, an operator might think they are adding a single endpoint when they actually replaced the entire list. Define merge policies for each data type.

### 4.3. Distinguishing missing, empty, and null

The following states can carry different meanings:

- Field absent: use default or inherit.
- Field present with empty value: request no value.
- Field is null: clear value or represent undefined per schema.
- Field has a value: use the supplied value.

Do not conflate these cases if configuration must support inheritance or clearing overrides.

## 5. Environment variables and command-line arguments

Environment variables and CLI arguments are commonly useful for startup configuration because they are easily passed from shells, service managers, container orchestrators, or deployment scripts.

### 5.1. Environment variables

Advantages:

- Easy to inject into a process at launch time.
- No need to edit configuration files inside an image.
- Can vary by deployment or environment.

Limitations:

- Usually strings, requiring parsing and validation.
- Child processes may inherit the environment unexpectedly.
- Values can leak through dumps/process inspection/logs if handled carelessly.
- Changing the environment of a shell or orchestrator does not automatically update the inherited environment of a running process.

Environment variables are typically startup inputs. Dynamic reloading requires another update channel or restarting the process.

### 5.2. Command-line arguments

CLI is suited for startup flags, execution modes, config paths, or deliberate overrides. Avoid placing secrets directly on the command line because some systems allow other processes or administrative tools to inspect argument lists.

### 5.3. Parsing and normalization

Configuration strings need to be parsed into explicit types:

- Integers with overflow checks.
- Durations with explicit units.
- Booleans with an accepted set of values.
- URLs/endpoints with valid schemes and hosts.
- Paths normalized for the operating system.
- Lists with clear delimiter/escaping rules.

Do not let different modules parse the same variable in different ways.

## 6. Configuration files and environment profiles

Configuration files are generally well-suited for nested structures, lists, and related groups of fields. You may have:

- Shared files.
- Files specific to development/test/staging/production.
- Instance override files.
- Files containing references to secrets.

### 6.1. Profiles should not change semantics

Environment profiles should adjust values appropriate for the environment without altering field meanings. For example, a timeout remains a duration in milliseconds across all profiles; only the numeric value changes.

### 6.2. Do not arbitrarily write runtime config back into source files

Some systems have both a desired config file and runtime status. If a process writes current status back into the same source config file, it can overwrite operator edits or create races among multiple writers.

Desired state and observed state should be stored/separated under a clear contract.

## 7. Dynamic configuration

Dynamic configuration allows tuning certain behaviors without restarting the entire process.

Commonly suitable examples:

- Log level.
- Feature flags.
- Rate limits.
- Sampling rates.
- Default timeouts for new requests.
- Queue sizes or concurrency limits if the runtime supports safe resizing.
- Endpoint lists or routing policies.

Not every field can change safely while running. Changing listen ports, allocator modes, memory layouts, fixed worker counts, or pool structures may require a restart or dedicated transition procedure.

### 7.1. Classifying mutability

| Configuration Category | Common Application Method | Example |
| --- | --- | --- |
| Immutable per process | Read only at startup | Runtime mode, listener binding |
| Reloadable snapshot | Build new snapshot then publish | Feature flags, log level |
| Live-adjustable resource | Adjust running resources via API | Worker limit, rate limiter |
| Requires migration/restart | Needs drain/recreate or restart | Storage backend, allocator strategy |
| Secret rotation | Update credentials and recreate connections | Database password, TLS certificate |

This classification is by application method. A specific system must publish which fields belong to which category.

## 8. Snapshots and publishing new configurations

A safe way to implement dynamic config is to avoid mutating individual fields currently being read by multiple threads. Instead:

1. Receive the new configuration.
2. Parse and validate thoroughly.
3. Build a new immutable snapshot.
4. Check relationships with current runtime state.
5. Publish the new snapshot via an appropriate synchronization mechanism.
6. New requests read the new snapshot.
7. In-flight requests can continue with the old snapshot if the contract requires per-request consistency.
8. Reclaim the old snapshot once no readers remain.

### 8.1. Avoiding half-old, half-new states

Suppose configuration consists of:

~~~
min_workers = 4
max_workers = 16
queue_capacity = 1000
~~~

If each field is updated individually, a thread might observe the new max_workers alongside the old queue_capacity. If two fields share an invariant, that transient state can be invalid.

Publishing the entire snapshot in one logical step ensures readers observe a consistent version.

### 8.2. Atomic pointer swap and equivalent mechanisms

An implementation can build the new snapshot off the read path, then swap the active reference via an atomic pointer swap or equivalent synchronization primitive. Readers acquire the snapshot once for the scope requiring consistency.

Lifetime management details depend on the runtime: reference counting, read-copy-update, epoch reclamation, locks, or immutable object graphs. Never free the old snapshot while readers are still using it.

### 8.3. Request-level consistency

A single request can read multiple configuration fields. If every read fetches the current global snapshot, the request might use version A for timeout and version B for retry policy. When related fields require consistency, the request should hold a reference to the same snapshot throughout its lifecycle or defined processing scope.

## 9. Reloading via signals, file watchers, or APIs

There are multiple ways to notify a process that configuration changed:

- Signals or control messages requesting a reload.
- File watchers monitoring filesystem changes.
- Admin APIs accepting new configuration.
- Config services emitting version/update events.
- Orchestrators updating mounted files or metadata.

A notification only indicates that changes should be inspected. It does not guarantee the contents are complete or valid.

### 9.1. File watchers must handle non-atomic file writes

A writer might truncate a file and write it incrementally. If a watcher reads right in the middle of writing, the process may see an empty or incomplete file.

A safe pattern:

1. The writer creates a temporary file on the same filesystem.
2. Writes the entire contents.
3. Flushes/syncs per durability requirements.
4. Atomically renames/replaces per filesystem semantics.
5. The watcher receives an event and reads the new file.
6. The runtime parses, validates, and publishes the snapshot.

File watchers can coalesce or drop events; compare versions/hashes or re-read final state rather than assuming a 1:1 correspondence between events and updates.

### 9.2. Reloading should not run inside a signal handler

Signal handlers usually have strict limits on safe operations. A handler should only record the request or trigger a wake-up; a normal thread then performs file reading, parsing, allocation, validation, and configuration publishing.

## 10. Dynamic configuration and existing resources

Configuration changes may require adjusting existing resources:

- Reducing worker count: do not kill workers currently processing tasks without a drain protocol.
- Increasing connection pools: account for database quotas and memory.
- Changing endpoints: decide whether to keep old connections until completion or close them immediately.
- Changing TLS certificates: create a new context and decide which context existing connections use.
- Reducing queue capacity: the current queue may already exceed the new limit.
- Changing rate limits: decide whether token/bucket state is preserved or reset.

### 10.1. Desired state and transitions

Rather than simply assigning a new value, some changes require a state transition:

1. Validate target state.
2. Prepare new resources.
3. Verify new resources are ready.
4. Shift traffic or ownership.
5. Drain old resources.
6. Release old resources.
7. Publish completion status.

If preparation fails, the system can remain on the old configuration.

### 10.2. Lowering limits must handle state currently above threshold

If 20 workers currently exist and new configuration drops max to 12, the runtime needs a rule: stop spawning new workers and scale down gradually as workers become idle, or drain with a deadline. Do not randomly kill 8 active workers if doing so loses work.

## 11. Dynamic configuration in multi-instance systems

In deployments with multiple processes/replicas, a config change may not apply simultaneously everywhere:

- Instance A has received version 12.
- Instance B is still running version 11.
- Instance C has not received the update due to disconnection.

This is a mixed-version state. It can be acceptable if the change is compatible; otherwise, a controlled rollout is needed.

### 11.1. Versions and acknowledgements

Each config revision should have a stable version or revision ID. Instances can report:

- Currently active version.
- Latest received version.
- Validation result.
- Timestamp of successful publication.
- Reason for rejection or retaining the old version.

The control plane can use acknowledgements to know whether a rollout completed or instances remain un-updated.

### 11.2. Eventual consistency vs. strong coordination

Some configs can converge eventually, such as log levels or sampling rates. Others require tight coordination, such as transaction locks, authorization policies, or schema migrations.

Do not demand instantaneous updates for every change unnecessarily; however, define the permissible mixed-version window and its impact.

### 11.3. Breaking changes

If new configuration requires schemas or behaviors that older instances do not understand, rollouts need to:

- Check capabilities/versions before publishing.
- Deploy code supporting the new config first.
- Use new fields in a backward-compatible manner.
- Roll out in stages.
- Remove old fields only after all instances have upgraded.

## 12. Configuration validation and schemas

A configuration schema should specify:

- Required and optional fields.
- Data types.
- Defaults.
- Value ranges.
- Units.
- Accepted enums.
- Cross-field relationships.
- Version/schema compatibility.
- Policy for unknown/unsupported fields.

### 12.1. Fail fast on invalid configurations

For startup config, validation errors should generally fail startup before accepting traffic. For dynamic config, invalid new revisions should be rejected while keeping the current revision active.

Do not silently replace invalid values with defaults if doing so hides deployment errors. If fallback exists, document it and make it observable.

### 12.2. Unknown fields

When a schema encounters unrecognized fields:

- Strict mode can reject them to catch typos.
- Permissive mode can ignore them to support compatible rollouts.

The policy must depend on configuration type. For security policies or resource limits, ignoring unknown fields can create dangerous behavior.

### 12.3. Units and normalization

A timeout field must specify milliseconds, seconds, or duration strings. Memory limits must specify bytes or other units. Do not let different modules interpret the same field differently.

Parse into a canonical internal type and format only at display boundaries.

## 13. Secrets and sensitive information in configuration

Not all configuration has the same sensitivity level. Secrets can include:

- Passwords.
- API tokens.
- Private keys.
- Certificate material.
- Database credentials.
- Signing keys or encryption keys.

### 13.1. Keep secrets out of logs

When logging config, use safe field allowlists or redaction. Avoid dumping the entire config object because credentials can end up in logs, traces, crash dumps, or telemetry.

### 13.2. Secret references

Instead of storing secrets directly in files, configuration can hold references to a secret manager or mounted secret files. The runtime must check read permissions and handle errors when secrets are unavailable.

### 13.3. Rotation

Secret rotation is a dynamic change with a lifecycle:

1. Receive new credentials/certificates.
2. Validate and prepare new contexts/connections.
3. Route new requests to the new credentials.
4. Let old connections drain or close per policy.
5. Revoke old credentials once no longer in use.

Do not revoke old secrets before all instances and connections have transitioned, unless following an explicit emergency procedure.

## 14. Configuration rollback

A new config revision can be schema-valid yet cause operational failures: wrong endpoint, overly low rate limit, overly large worker count, or a feature flag increasing error rates.

Rollback requires:

- Retaining previous versions.
- Knowing which instance is running which version.
- Ability to republish a known-good revision.
- Determining whether resource transitions are reversible.
- Monitoring metrics after rollback.
- Avoiding oscillation between two versions.

### 14.1. Validation does not guarantee operational success

Schema validation only checks structure and certain invariants. A properly formatted endpoint can still be unreachable; a properly formatted certificate can still be expired; a valid worker limit can still exceed actual capacity.

Readiness probes, connectivity checks, or canary rollouts may be needed before full deployment.

### 14.2. Rollback is not always reversible

Changing log levels is easily reversible. Changing database schemas, file formats, or rotating secrets may require migrations/compensations. Dynamic config should not mutate persistent data state without a compatibility plan.

## 15. Configuration and security

Configuration can alter security boundaries:

- Enabling/disabling authentication.
- Changing access permissions.
- Opening network listeners.
- Permitting new filesystem paths.
- Changing certificates or trust stores.
- Enabling debug endpoints.
- Changing per-tenant rate limits or policies.

Such changes require controls over who can edit, who approves, how they are audited, and how they roll back.

### 15.1. Least privilege

A process should only have read access to the config/secret files it needs. The config service should authenticate callers and restrict who can publish sensitive fields.

### 15.2. Audit trail

Record:

- Who or which system made the change.
- Old and new versions.
- Timestamp and reason.
- Scope of affected instances/tenants.
- Validation and rollout outcomes.

Do not record raw secrets in audit logs.

## 16. Mutable configuration and concurrency

Dynamic config is read by multiple threads while another thread publishes a new revision. Ensure readers never observe partially modified or already freed objects.

Strategies can include:

- Immutable snapshots and atomic publication.
- Read-write locks.
- Versioned state.
- Copy-on-write.
- Message passing via an owner thread.

### 16.1. Avoid unsynchronized per-field mutation

If configuration contains interrelated fields, do not update fields via independent writes and expect readers to observe a consistent state. Publish a snapshot/version instead.

### 16.2. Readers hold snapshot lifetimes

When a reader acquires a snapshot, ensure the snapshot lives long enough for the entire usage scope. Mechanisms can include reference counts, locks, epochs, or per-task ownership.

Do not free the old revision immediately after swapping the pointer if other threads are still reading it.

## 17. Configuration changes and in-flight request behavior

When new config is published, define its scope of effect:

- New requests use the new config.
- In-flight requests continue using the old snapshot.
- Certain policies apply immediately even to current requests.
- Certain changes only take effect once connections/workers are recreated.

For example, changing the default request timeout usually applies only to requests started after publication. In-flight requests already have their own deadlines; changing config should not silently extend or shorten those deadlines unless specified by the contract.

### 17.1. Feature flags

Feature flags can be read per request or snapshotted at the start of a request. If a multi-step workflow reads a flag multiple times and the flag changes mid-flight, the workflow may traverse two inconsistent logic branches.

For workflows requiring consistency, capture a versioned flag set at workflow start and use it until completion.

### 17.2. Rate limits and token buckets

Changing a rate limit might preserve existing tokens, reset the bucket, or scale tokens proportionally. Each choice impacts bursting differently. Define semantics rather than just swapping a number.

## 18. Example: updating log level and worker limit while a service is running

A service is running with:

~~~
log_level = INFO
worker_min = 4
worker_max = 12
queue_capacity = 500
~~~

The operator wants to change log level to DEBUG and reduce worker_max to 8.

Procedure:

1. Receive new config revision.
2. Parse and verify worker_min <= worker_max.
3. Check queue and resource budgets.
4. Build a new snapshot.
5. Publish snapshot version 42.
6. Logger applies DEBUG to new log records.
7. Worker manager stops spawning new workers and drains excess workers above 8 as they become idle.
8. In-flight requests retain the old snapshot if consistency is needed; new requests read version 42.
9. Monitor queue depth, latency, CPU, and log volume.
10. If DEBUG spikes load or worker reduction pushes latency over threshold, roll back the revision.

```mermaid
sequenceDiagram
    participant O as Operator / Config service
    participant V as Validator
    participant R as Runtime config manager
    participant L as Logger
    participant W as Worker manager
    O->>V: Submit revision 42
    V->>V: Parse, validate and check invariants
    V-->>O: Accept or reject
    V->>R: Publish immutable snapshot
    R->>L: Apply log level for new records
    R->>W: Reconcile worker target
    W->>W: Drain excess workers safely
    R-->>O: Report applied version
    O->>O: Observe metrics / rollback if needed
```

## 19. Measurement and diagnostics

Useful metrics:

| Metric | Meaning |
| --- | --- |
| Active config version | Version currently used by the process |
| Desired config version | Version the control plane wants applied |
| Config reload attempts | Number of read/reload attempts |
| Validation failures | Number of rejected configurations |
| Apply duration | Time from receipt to publication |
| Apply failures | Number of failed publications or resource transitions |
| Instance version skew | Version differences across instances |
| Rollback count | Number of reversions to a previous revision |
| Startup config errors | Parse/validation errors at startup |
| Secret rotation status | Credential/certificate transition status |
| Resource transition duration | Time to drain/recreate pools or workers |
| Config source and precedence | Winning source during merge resolution |

### 19.1. Symptoms and possible causes

| Symptom | Possible Cause | Investigation Direction |
| --- | --- | --- |
| File edited but process behavior unchanged | Process reads config only at startup | Check reload support and active version |
| Process startup fails | Parse, validation, or dependency initialization error | Inspect field, schema, and startup stage |
| One instance uses different values than others | Config rollout not converged or different precedence | Compare version, source, and effective config |
| Reload succeeded but behavior is wrong | Validation missed operational invariants | Inspect resource transitions and runtime state |
| Readers see mixed configuration fields | Non-atomic per-field updates | Check snapshot/version publication |
| File reload occasionally reads empty file | Writer truncated/wrote in place while watcher read | Use temp file + atomic replace |
| Rollback does not restore behavior | Change created side effects or irreversible state | Check migrations, connections, and persistent state |
| New secret is not used | Old connections/contexts hold old credentials | Check rotation and connection lifecycle |
| Logs contain credentials | Unredacted dump of entire config | Check logging allowlist and secret references |
| Config update increases latency | Worker/pool/rate-limit transition or resource pressure | Measure queue, CPU, pool wait, and apply timing |

### 19.2. Investigation workflow

1. Determine whether the field is startup-only, reloadable, or requires restart/migration.
2. Inspect effective config and source precedence on the affected instance.
3. Compare desired version against active version.
4. Check parsing, schema validation, and cross-field invariants.
5. Verify whether snapshots are published atomically or fields are updated individually.
6. Check which config version in-flight requests hold.
7. Inspect resources needing drain/recreate and operations still in flight.
8. Cross-reference audit trails, rollout acknowledgements, and metrics.
9. If rolling back, verify the prior revision remains compatible with current state.

## 20. Safe design principles

- **Classify each field's lifecycle:** startup-only, reloadable, live-adjustable, or requires restart.
- **Publish precedence:** define which source overrides and how lists/objects merge.
- **Validate before applying:** check types, ranges, units, and cross-field invariants.
- **Use startup snapshots:** components initialize from one consistent set of values.
- **Publish dynamic config by version:** avoid mutating structures currently used by readers.
- **Preserve snapshot lifetimes:** do not reclaim old revisions while readers hold references.
- **Scope effectiveness per request:** new requests and in-flight requests may use different versions.
- **Handle resource transitions:** drain, recreate, or shift traffic procedurally.
- **Protect secrets:** use secret references, least privilege, redaction, and overlapping rotation.
- **Support rollback:** store prior good revisions and understand which changes are irreversible.
- **Observe rollouts:** track version skew, validation, and apply results per instance.
- **Do not treat notifications as valid content:** file watchers/signals only prompt a check; still parse and validate.
- **Audit changes:** record author, version, reason, and impact scope.

## 21. Common misconceptions

**"Editing an environment variable updates a running process."** Usually false. Processes typically receive their environment at creation time; edits in a shell or orchestrator do not automatically modify an inherited environment.

**"Configuration in files is always dynamic."** False. A process may read the file only once at startup.

**"Dynamic config means every field can change."** False. Port bindings, allocator modes, or resource structures may require a restart or migration.

**"A file watcher firing an event means the file is complete."** False. A writer may be mid-write; atomic replace, re-reading, and validation are required.

**"A schema-valid config will definitely work."** False. A properly formatted endpoint can still be unreachable; a valid resource limit can still exceed actual capacity.

**"Updating fields one by one is good enough."** Not if multiple fields share invariants. Readers can observe half-old, half-new states.

**"Publishing a new version means all running requests immediately use it."** Not necessarily. Requests may retain the old snapshot to ensure consistency.

**"Rollback just means re-sending the old file."** Not if the change caused irreversible side effects, migrations, or resource transitions.

**"You can log the entire effective config for debugging."** Unsafe if it contains passwords, tokens, private keys, or sensitive data.

## 22. Self-check

**Question 1.** How does startup configuration differ from dynamic configuration?

**Answer:** Startup config is read/validated before initialization and typically stays stable over the process lifetime; dynamic config can be published while the runtime is operating via a dedicated reload workflow.

**Question 2.** Why is a startup snapshot needed?

**Answer:** So components initialize from the same consistent set of values, avoiding reading configuration that changes mid-initialization.

**Question 3.** Does changing an environment variable in a shell update a running process?

**Answer:** Not automatically. A process usually receives a copy of its environment at creation time.

**Question 4.** Why should dynamic config publish snapshots rather than mutating individual fields?

**Answer:** Readers need to observe a consistent version; updating fields individually can create temporarily invalid combinations.

**Question 5.** When reloading a file, why should the writer write to a temp file and atomically replace?

**Answer:** So readers do not observe truncated or partially written files; the runtime reads a complete version before validating.

**Question 6.** Is a schema-valid new config guaranteed to apply successfully?

**Answer:** No. Dependencies might be unreachable or resource transitions might fail; operational checks are needed and the old version must be retained if apply fails.

**Question 7.** When lowering a worker limit, why shouldn't excess workers be killed immediately?

**Answer:** Workers may be processing active requests/jobs. Stop accepting new work and drain according to policy to avoid losing work.

**Question 8.** Why does secret rotation require an overlap period?

**Answer:** Instances and connections may not switch simultaneously. Keeping old credentials during the transition avoids disrupting components that have not yet updated.

**Question 9.** Why might in-flight requests continue using the old config?

**Answer:** Holding the same snapshot within a request keeps related fields consistent, avoiding the first half using an old policy and the second half using a new policy.

**Key takeaway:** Startup configuration is read, validated, and snapshotted before the runtime accepts work; dynamic configuration requires versioning, validation, consistent publication, and resource transition workflows. Precedence across files, environments, CLI, and remote sources must be clear. Not every field is reloadable; in-flight requests can retain old snapshots while new requests use the latest version. File watchers only signal change, not file completeness; secrets require redaction and overlapping rotation. Monitor active versions, apply results, instance skew, and rollbacks to manage configuration across general software runtimes, independently of programming language.
