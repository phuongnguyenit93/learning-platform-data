# Recording Effective Configuration to Reproduce Program Behavior

A program can receive configuration from many places: defaults packaged with the application, configuration files, environment variables, command-line arguments, remote configuration management systems, secret managers, service discovery, and values inferred dynamically by the runtime. These sources can override or supplement one another. Therefore, saving only a single configuration file is rarely enough to know which values the program actually ran with.

**Effective configuration** is the final set of values that the runtime resolved, validated, normalized, and applied to a component at a given point in time. Recording effective configuration aids incident investigation, comparing runs, auditing changes, and reproducing behavior in test environments.

However, program behavior also depends on artifact versions, runtimes, operating systems, dependencies, input data, external state, and timing factors. A good configuration record should accompany environment metadata and value provenance while protecting secrets and sensitive data.

This lesson belongs to the **Environment Configuration** chapter of **RUNTIME_FUNDAMENTALS**: understanding the runtime of programs and software in general, not tied to any single programming language. The focus is on recording the actual applied configuration to explain and reproduce program behavior.

## Learning objectives

After this lesson, learners will be able to:

1. Distinguish input configuration, resolved configuration, and effective configuration.
2. Explain how multiple configuration sources combine under precedence and merge policies.
3. Record provenance for every configuration value.
4. Design configuration snapshots with versions, generations, and activation timestamps.
5. Distinguish static configuration from configuration modifiable while running.
6. Identify environment, artifact, and dependency details needed to reproduce behavior.
7. Protect secrets and sensitive data in snapshots, logs, and telemetry.
8. Use fingerprints or hashes to compare configurations without exposing data.
9. Understand limits of reproducibility when external state and nondeterminism exist.
10. Design workflows to capture, replay, test, and store effective configurations.

## 1. What is effective configuration?

Configuration is the data governing how a component operates. It can determine:
- The network port a service listens on.
- Addresses of dependencies to connect to.
- Limits for workers, queues, and timeouts.
- Which features are enabled.
- File paths or data directories.
- Retry, caching, and logging policies.
- Locale, timezone, or output formatting.
- Resource limits and concurrency levels.

A program can receive multiple values for the same key. For example, a config file sets timeout to 5 seconds, an environment variable sets it to 8 seconds, and a startup argument sets it to 10 seconds. The runtime needs an explicit rule to decide which value takes effect.

### 1.1. Three layers to distinguish

- **Raw configuration inputs:** raw values obtained from files, environments, command lines, remote stores, or other sources.
- **Resolved configuration:** the result after applying precedence, merge policies, defaults, and type conversions.
- **Effective configuration:** configuration that has passed validation and is actually applied by runtime components.

A resolved value is not guaranteed to be applied yet. For instance, a config reload may parse cleanly while components have not switched to the new generation. Therefore, distinguish a created snapshot, an accepted snapshot, and the currently active snapshot.

### 1.2. Example

Suppose a service configures a timeout:

| Source | Value |
| --- | ---: |
| Application default | 3 seconds |
| Configuration file | 5 seconds |
| Environment | 8 seconds |
| Command line | 10 seconds |
| Effective value | 10 seconds if command line holds highest precedence |

In this case, saving the configuration file showing 5 seconds will not explain the process's 10-second timeout behavior. The effective snapshot must record the final value and the winning source.

### 1.3. Effective configuration is scoped

Configuration can apply at multiple scopes:
- Whole process.
- A service or subsystem.
- A worker or thread pool.
- A tenant.
- A request or job.
- A connection or session.
- A plugin or module.

Never assume a single process-level snapshot describes every request. If per-tenant or per-request overrides exist, record the corresponding scope and generation.

## 2. Configuration sources and precedence rules

Runtimes can receive configuration from many sources. Common sources include:

1. Default values packaged inside the artifact.
2. Local configuration files.
3. Environment variables.
4. Command-line arguments.
5. Remote configuration services.
6. Secret managers or credential providers.
7. Service discovery and deployment platform metadata.
8. Values derived from environment or runtime state.
9. Overrides per tenant, request, or feature flag.

### 2.1. Precedence

Precedence determines which source wins when multiple sources supply the same key. An illustrative rule:

```text
built-in defaults
    < configuration files
    < environment variables
    < command-line arguments
    < explicit runtime override
```

This is solely an example. Real systems may place remote configuration or deployment policies differently. What matters is that precedence is defined, tested, and recorded.

### 2.2. Precedence can differ per key

Not every key should allow overrides from every source. Examples:
- Ports may be assigned by the deployment platform.
- Secrets are fetched solely from the secret manager.
- Security policies may be locked by administrators.
- Log levels may permit temporary overrides.
- Feature flags may be managed by the control plane.

Per-key policies prevent lower-trust sources from overriding critical security settings.

### 2.3. Merge policy

When two sources both contain an object or collection, the runtime needs to know how to combine them:
- Replace: higher-priority source replaces the entire old value.
- Deep merge: recursively merges child fields.
- Append: appends elements to a list.
- Set union: combines distinct elements.
- Reject conflict: fails when multiple sources declare the key.
- Keyed merge: merges list elements by an identifier.

Unclear merge policies can yield different configs across runtime versions. For example, replacing a plugin list vs. appending plugins carry very different semantics.

### 2.4. Missing, null, and empty

Distinguish:
- Key undeclared.
- Declared with null value.
- Empty string.
- Empty list.
- Default value.
- Intentionally disabled value.

If all are treated identically, the runtime cannot tell whether an operator wants to inherit a default or explicitly clear a value.

### 2.5. Precedence must be explainable

When investigating an unexpected value, operators need to know:
- Which sources supplied the key.
- Which sources held override authority.
- Which source won.
- Whether any merges or transforms occurred.
- Whether the value was normalized or clamped.

Recording only the final outcome without provenance reveals what the program used, yet fails to explain why.

## 3. Resolving, validating, and applying configuration

Constructing effective configuration should follow clear steps.

### 3.1. Configuration pipeline

```mermaid
flowchart TD
    A["Read configuration sources"] --> B["Normalize key names and types"]
    B --> C["Apply defaults, precedence, and merges"]
    C --> D["Build resolved snapshot"]
    D --> E["Validate schema and invariants"]
    E -->|Valid| F["Prepare component updates"]
    E -->|Invalid| X["Reject and report error"]
    F --> G["Commit / activate generation"]
    G --> H["Record effective snapshot and provenance"]
```

### 3.2. Parse and normalize

Raw sources can contain strings, numbers, booleans, or structured data. The runtime must convert them to internal types:
- "5000" may convert to a 5-second duration or integer 5000.
- Key names may normalize to a single convention.
- Relative paths may resolve to absolute paths.
- Addresses may normalize.
- Enums or flags must be checked against valid ranges.

Normalization must keep semantics clear. Never silently convert an invalid value into a default without logging a warning or provenance.

### 3.3. Schema validation

A schema can specify:
- Data types.
- Required fields.
- Value ranges.
- Patterns or formats.
- Cross-field relationships.
- Deprecated or unknown fields.
- Version of the configuration structure.

For example, timeout must exceed 0; min workers cannot exceed max workers; queue capacity must fit policy bounds; endpoints must carry valid schemes.

### 3.4. Semantic validation

A configuration can pass schema checks yet still be operationally invalid:
- Port is a valid number yet already bound by another process.
- Path exists yet the process lacks read permissions.
- TLS is enabled yet the certificate is missing.
- Worker count exceeds resource limits.
- Sub-step timeout exceeds overall deadline.
- Feature flag enables an uninstalled dependency module.

Semantic validation must inspect conditions tied to the execution environment and dependencies.

### 3.5. Prepare and commit

For dynamic configuration, avoid mutating fields piecemeal arbitrarily. Components might observe half-old, half-new states.

A safe workflow typically:
1. Parses and validates the new snapshot.
2. Prepares new resources if needed.
3. Checks whether components can transition.
4. Commits a new generation.
5. Directs new requests/tasks to the new generation.
6. Drains borrowers using the old generation.
7. Cleans up old resources.

If prepare fails, the runtime keeps the current generation or transitions according to defined policy.

## 4. Provenance: origin of each value

**Configuration provenance** describes where a value originated and what transformations it underwent before being applied.

### 4.1. Useful provenance metadata

For each key, record:
- Normalized key name.
- Effective value or redacted representation.
- Source category.
- Source identifier, e.g., filename or secret reference name.
- Precedence rank or policy.
- Whether it was overridden.
- Whether it underwent transformation/normalization.
- Schema version.
- Resolution timestamp.
- Target component and scope.

### 4.2. Provenance example

| Key | Effective Value | Source | Transformation |
| --- | --- | --- | --- |
| request_timeout | 10 s | Command line | Parse duration |
| worker_limit | 24 | Environment | Parse integer |
| log_level | info | Config file | Normalize lowercase |
| tls_certificate | Redacted | Secret manager reference | Resolve secret handle |
| cache_enabled | true | Built-in default | None |

This table answers both "what value is active?" and "why was that value chosen?".

### 4.3. Provenance does not need to store full raw inputs

Config files may contain unrelated or sensitive details. Instead of copying entire files into logs, systems can store:
- Source identifiers.
- Source revisions or versions.
- Keys participating in resolution.
- Winning source per key.
- Secret-free snapshot fingerprints.

If raw inputs must be retained for auditing, store them in a vault with dedicated access controls, retention, and encryption.

### 4.4. Provenance of computed values

Some values are derived by the runtime from multiple inputs. For example, worker count might derive from CPU quota, memory limit, and policy. Provenance should record the underlying inputs and formula/policy version, not just the final number.

## 5. Effective configuration snapshot

A **snapshot** is a consistent record of configuration resolved and applied at a point in time or generation.

### 5.1. What should a snapshot contain?

- Snapshot ID.
- Configuration generation.
- Component/service identity.
- Scope: process, tenant, worker, or request.
- Schema version.
- Snapshot creation time.
- Activation time.
- Suitably redacted effective values.
- Per-key provenance.
- Source revisions/versions.
- Validation results.
- Fingerprint.
- References to artifact and environment manifests.

### 5.2. Example redacted snapshot

```json
{
  "snapshot_id": "cfg-2026-04-18-00042",
  "generation": 42,
  "component": "document-service",
  "scope": "process",
  "schema_version": 3,
  "activated_at": "2026-04-18T10:30:00Z",
  "values": {
    "request_timeout_ms": 8000,
    "worker_limit": 24,
    "log_level": "info",
    "tls_enabled": true,
    "database_password": "[REDACTED]"
  },
  "provenance": {
    "request_timeout_ms": "environment",
    "worker_limit": "deployment-policy",
    "log_level": "config-file",
    "tls_enabled": "built-in-default",
    "database_password": "secret-manager:db-prod/version-17"
  },
  "artifact_digest": "sha256:...",
  "environment_id": "env-7f2a",
  "fingerprint": "sha256:..."
}
```

This structure is illustrative. Snapshots must not contain actual secret values. Service names, timestamps, and IDs should reflect actual deployment system values.

### 5.3. Created, validated, and active snapshots

Several lifecycle states may exist:
- Candidate: newly resolved snapshot.
- Validated: schema and semantic checks passed.
- Prepared: required resources are ready.
- Active: component committed the generation.
- Superseded: replaced by a newer generation.
- Rejected: snapshot was not applied.

Recording states prevents confusing a loaded config file with the configuration actively governing behavior.

### 5.4. Atomic snapshots

A snapshot should represent a consistent state. If a runtime reads half its keys before a reload and the other half afterward, the snapshot could record a combination that was never active together.

Using immutable config objects, version pointers, or atomic swaps ensures components see one coherent generation. In-flight requests can keep using the old snapshot per policy while new requests pick up the new snapshot.

### 5.5. Fingerprints

A fingerprint is a hash of the snapshot's canonical representation. It helps:
- Compare whether two processes share identical effective config.
- Detect configuration changes.
- Tag logs/traces with a generation.
- Detect config drift.
- Avoid logging the entire configuration on every event.

Canonicalization must define key ordering, encoding, numeric types, duration formatting, and defaults. Never hash low-entropy secrets directly for public output; use secret version references or secure fingerprints per policy.

## 6. Static configuration and dynamic configuration

Not all configuration remains immutable over a process's lifetime.

### 6.1. Static configuration

Static configuration is typically read at startup or module load. Changes may require a restart:
- Listener address/port.
- Runtime memory limits.
- Native library paths.
- Thread models.
- Certain TLS or allocator options.
- Queue structures that cannot resize dynamically.

Record the startup snapshot and clearly specify which keys require a restart to take effect.

### 6.2. Dynamic configuration

Dynamic configuration can update while a process runs:
- Log levels.
- Feature flags.
- Retry policies.
- Rate limits.
- Cache TTLs.
- Certain timeouts.
- Routing or endpoint configs.

Dynamic updates need validation, activation timing, generations, and rollback policies.

### 6.3. Not every key is safe to reload

Some values can change immediately; some can only change when no operations are active; some require restarts. Config schemas should classify keys:
- Dynamic-safe.
- Requires-drain.
- Requires-restart.
- Immutable-after-startup.

If a runtime silently accepts a key yet cannot apply it, the snapshot must reflect that state.

### 6.4. Configuration change timeline

For dynamic configuration, a single snapshot is insufficient to replay an entire incident. Maintain a timeline:
- Old generation.
- Received change.
- Validation result.
- Activation timestamp.
- Which processes/workers received the generation.
- When the old generation finished draining.
- Any rollback or superseding event.

```mermaid
sequenceDiagram
    participant C as Config control plane
    participant R as Runtime
    participant W as Workers
    C->>R: Publish candidate generation 43
    R->>R: Parse and validate
    R->>R: Prepare resources
    R->>W: Activate generation 43
    W-->>R: Acknowledge activation
    R->>R: Mark generation 42 superseded
    R->>R: Drain old borrowers
```

### 6.5. Per-request snapshots

If configuration can change mid-request, a request might read values across different generations, causing inconsistent behavior.

One design pattern binds each request to the active snapshot generation at start. Sub-steps use the same snapshot or pass explicit config context. When the request finishes, the runtime releases its reference to the old generation.

## 7. Environment information to record

Configuration is not the only factor shaping behavior. Record execution environment context at an appropriate level.

### 7.1. Runtime and artifacts

- Artifact/build ID.
- Digest of binary, package, or container image.
- Runtime/VM version.
- Compiler/JIT/AOT mode, if relevant.
- Runtime flags.
- ABI and architecture.
- Module/plugin versions.
- Dependency lockfile or package manifest identity.

Version names alone are not always sufficient; digests pinpoint the exact artifact executed.

### 7.2. Operating system and hardware

- OS name and version.
- Kernel version.
- CPU architecture and relevant features.
- Memory limits and CPU quotas.
- Container/cgroup or sandbox limits.
- Filesystem and mount options if impactful.
- Process user/group and permission context at a safe level.

Not every app needs exhaustive hardware specs. Capture only factors capable of affecting semantics, performance, or reproducibility.

### 7.3. Locale, timezone, and clocks

- Locale.
- Timezone.
- Default encoding if used by the runtime.
- Clock source or clock policy when relevant.
- Timestamp and known clock skew across distributed systems.

A program parsing dates or formatting numbers can yield different results under different locales/timezones despite identical business configs.

### 7.4. Networks and dependencies

- Logical endpoints or service identities.
- Dependency versions.
- TLS policy/certificate identity references.
- DNS/service discovery revisions if relevant.
- Protocol versions.
- Negotiated features/capabilities.
- Actual timeouts and retry policies.

Avoid storing tokens, credentials, or sensitive payloads. Log safe service identities, versions, and references rather than secrets.

### 7.5. Input data and external state

Reproducing a failure may require:
- Request/job IDs.
- Input schema/version.
- Anonymized fixtures or input data.
- Database schema version.
- Snapshot/checkpoint IDs.
- Message IDs or sequences.
- Relevant cache or dependency states.

Never copy personal data or secrets into diagnostics solely for reproducibility. Use IDs, anonymized fixtures, or access-controlled archives.

## 8. Reproducing environments and levels of reproducibility

**Reproducibility** is the ability to recreate an observed behavior or outcome under sufficiently equivalent conditions. Not every system can be reproduced bit-for-bit.

### 8.1. Levels of reproduction

| Level | Goal | Typically Required Conditions |
| --- | --- | --- |
| Config reproduction | Reuse effective configuration. | Snapshot, provenance, and schema version. |
| Environment reproduction | Reconstruct a closely matching environment. | Artifact digest, runtime, OS/architecture, dependencies, and resource limits. |
| Behavioral reproduction | Reproduce the observed bug or result. | Configuration, environment, inputs, external state, and timeline. |
| Deterministic replay | Re-execute the same event sequence in exact order. | Event/input logs, clock control, random seeds, state snapshots, and concurrency control. |
| Bit-for-bit reproduction | Produce byte-for-byte identical artifacts or outputs. | Toolchain, build inputs, timestamps, ordering, and nondeterminism strictly controlled. |

The required level depends on your goal. Investigating a timeout usually needs behavioral reproduction; verifying reproducible builds demands stricter conditions.

### 8.2. Identical configuration does not guarantee identical behavior

Two processes with the exact same effective config can still diverge due to:
- Different artifact digests.
- Different dependency versions.
- Different inputs or database state.
- Different timing of external service calls.
- Different random seeds.
- Different thread scheduling.
- Different clocks or timezones.
- Different CPU features or resource quotas.

Thus, a configuration snapshot is one piece of a reproduction bundle, not the whole bundle.

### 8.3. External state

Databases, caches, message brokers, and external services change after an incident. Without snapshots or event logs, replays can hit different data even with identical config.

Identify sources of truth and ways to construct safe fixtures, checkpoints, or staging environments. Never replay side effects directly against production just to reproduce a bug.

### 8.4. Nondeterminism

Some behaviors depend on:
- Thread interleaving.
- Race conditions.
- Network latency.
- Distributed ordering.
- Randomness.
- Clock timing.
- Kernel scheduling.
- Hardware behavior.

Deterministic replay requires capturing or controlling these sources at an appropriate level. Ordinary logging does not automatically provide enough detail to recreate exact execution order.

## 9. Capturing configuration and environment at runtime

Capturing only at startup misses dynamic changes. Runtimes must know when to build snapshots and which operations they attach to.

### 9.1. Startup capture

When a process starts:
1. Record artifact/runtime identity.
2. Resolve configuration sources.
3. Validate and normalize.
4. Create candidate snapshot.
5. Activate the initial generation.
6. Log effective snapshot ID/fingerprint.
7. Start accepting traffic after readiness.

If startup fails before activation, diagnostics should reveal at which step the candidate snapshot was rejected.

### 9.2. Change capture

When configuration changes:
- Record source revision.
- Record old and new generations.
- Record changed keys in redacted form.
- Record validation result.
- Record activation time.
- Record acknowledging components.
- Record rollbacks or failures if any.

### 9.3. Attaching snapshots to requests/jobs

Logs, traces, or job records can carry:
- Configuration generation.
- Snapshot fingerprint.
- Artifact/build ID.
- Environment ID.
- Feature flag revision.

This lets any request be traced back to the exact config it used, even if the process reloaded configuration afterward.

### 9.4. Sampling and retention

Not every request needs to store the full context. You can:
- Attach ID/fingerprint to every trace.
- Store full snapshots per generation.
- Record richer detail on errors or sampled requests.
- Persist event timelines when incidents trigger.
- Apply retention policies aligned with sensitivity and audit needs.

Snapshots should persist long enough for investigation without retaining sensitive data longer than needed.

## 10. Secrets and sensitive data

Effective configurations can contain passwords, tokens, private keys, certificate material, connection strings, or identifying details. Writing full snapshots to logs creates security risks.

### 10.1. Do not log secret values

Snapshots should generally record:
- Secret reference names.
- Secret manager identity.
- Version or revision.
- Resolution timestamp.
- Present/absent status.
- Relevant policies or scopes.

Never log plaintext secrets. Nor should you publicly expose unkeyed hashes of low-entropy secrets; attackers can brute-force them via dictionaries.

### 10.2. Schema-driven redaction

Redaction should rely on key metadata:
- Secret/password/token/private_key: never emit values.
- Personal data: mask or omit per policy.
- Internal endpoints: log only when permitted.
- Non-sensitive operational values: can be logged fully.
- Free-form strings: classify cautiously as they may embed credentials.

Do not rely solely on top-level key names; secrets can hide inside connection strings or nested objects.

### 10.3. Safe fingerprinting

To compare secret versions, prefer version/reference IDs issued by the secret manager. If internal fingerprints are needed, use keyed mechanisms and restrict access per threat model. Never treat a fingerprint as proof that a secret value is safe to publish.

### 10.4. Access, encryption, and retention

Snapshots can expose topology, endpoints, policies, or sensitive operational metadata. Ensure:
- Role-based access control.
- Encryption at rest and in transit.
- Auditing of reads/exports.
- Retention and deletion policies.
- Separation of operational snapshots from secret stores.
- Redaction before shipping logs/telemetry externally.

### 10.5. Replaying with secrets

Replay environments should never need production secrets when test credentials suffice. If secrets must be referenced, point to authorized replay-environment secrets and guarantee no real secrets are copied into bundles.

## 11. Config drift and environment comparison

**Config drift** is the state where instances or environments no longer run the intended identical configuration. Drift can be intentional or result from an instance missing updates.

### 11.1. Types of drift

- Instances on different generations.
- Differing environment variables.
- Config files at different revisions.
- Missed remote config updates.
- Inconsistent secret versions.
- Feature flags differing by scope.
- Differing runtime flags or resource limits.
- A node running an older artifact.

### 11.2. Comparing fingerprints

Fingerprints detect divergent snapshots. Still, compare by scope:
- Which keys must match strictly?
- Which keys may vary by region/instance?
- Must secret references match versions?
- Which runtime-generated values are excluded from comparison?
- Are timestamps or paths normalized before hashing?

A differing hash does not automatically indicate an error. Controlled diffing reveals which keys differ and why.

### 11.3. Drift detection

Periodically:
1. Collect active snapshots from each instance.
2. Compare against desired configuration.
3. Classify permissible vs. impermissible differences.
4. Alert on instances failing to acknowledge generations.
5. Reconcile or roll back per policy.

### 11.4. Desired state vs. effective state

- Desired state is what the control plane wants applied.
- Effective state is what the instance actually applied.

These two states can diverge during rollouts or when instances error out. Observability must surface both, not just report that the control plane published successfully.

## 12. Versioning and schema evolution

Configurations evolve over time. Without schema versioning, new runtimes can misread old files or old runtimes can silently ignore critical fields.

### 12.1. Schema version

Schema version describes the structure and semantics of configuration. It lets the runtime:
- Select the right parser/validator.
- Apply migrations.
- Reject unsupported formats.
- Flag deprecated fields.
- Record versions in snapshots.

### 12.2. Migration

Migrations convert older configs to new structures:
- Renaming keys.
- Converting units.
- Splitting one field into several.
- Updating defaults.
- Changing merge policies.
- Normalizing enums.

Migrations must be explicit and testable. Never silently alter the meaning of an existing value.

### 12.3. Unknown fields

Policies for unrecognized fields include:
- Reject: suitable when unknown fields could alter semantics or security.
- Ignore with warning: suitable for optional fields and planned forward compatibility.
- Preserve: retain fields for proxying/forwarding to downstream components.
- Feature-gated: accept only when a capability is enabled.

### 12.4. Backward and forward compatibility

New runtimes can read old schemas if migrations exist. Old runtimes should read new schemas only when forward-compatibility rules ensure new fields do not break mandatory semantics.

A version number alone never replaces contracts on defaults, unknown fields, and migrations.

## 13. Reproducing incidents with a configuration bundle

A **reproduction bundle** is the minimal set of artifacts and metadata needed to reconstruct incident conditions.

### 13.1. Bundle contents

- Redacted effective configuration snapshot.
- Provenance and source revisions.
- Schema version.
- Artifact/build digest.
- Runtime, OS, and architecture.
- Dependency identities/versions.
- Runtime flags and resource limits.
- Locale/timezone/clock policies, if relevant.
- Feature flag revisions.
- Anonymized input fixtures or request metadata.
- External state checkpoints/references, if permitted.
- Event timelines, correlation IDs, and traces.
- Random seeds or scheduler controls, if reproducible.

### 13.2. Replay workflow

```mermaid
flowchart TD
    A["Select incident / request ID"] --> B["Locate snapshot generation"]
    B --> C["Fetch artifact and environment identity"]
    C --> D["Build isolated environment"]
    D --> E["Restore fixtures / external state"]
    E --> F["Load redacted config and test secrets"]
    F --> G["Replay inputs / event timeline"]
    G --> H["Compare outputs, errors, and traces"]
    H --> I["Document differences and replay limits"]
```

### 13.3. Never replay side effects into production

Replays should run in isolated environments or against mocked dependencies. If operations produce side effects like sending emails, processing payments, creating resources, or publishing messages, use mocks/sandboxes or dedicated idempotency keys.

### 13.4. Bundles may be incomplete

If an incident hinges on a rare race, altered external services, or unsaveable data, a bundle may only reproduce behavior approximately. Clearly document:
- Which conditions were reproduced.
- Which conditions were simulated.
- Which data was redacted.
- Which dependencies are no longer at identical versions.
- Which outcomes can be compared accurately.

## 14. Observability and investigation

Configuration snapshots become truly actionable when linked to logs, metrics, traces, and deployment state.

### 14.1. Fields to attach to telemetry

- Service/component identity.
- Process/instance ID.
- Build/artifact digest.
- Configuration generation.
- Snapshot fingerprint.
- Environment ID.
- Dependency versions or logical identities.
- Request/job/correlation ID.
- Feature flag revision, if relevant.

### 14.2. Configuration metrics

- Active generation per instance.
- Last config update timestamp.
- Config validation failure count.
- Activation success/failure.
- Instances failing to acknowledge a generation.
- Config drift count.
- Reload duration.
- Requests currently pinned to old generations.
- Snapshot capture failures.
- Secret reference resolution failures.

### 14.3. Configuration change logs

A config change event should record:
- Prior and new generations.
- Actor or source system.
- Change request/revision ID.
- Changed keys in redacted form.
- Validation result.
- Activation result.
- Timestamp and scope.
- Rollback reason, if any.

Do not log raw configs or secret values merely to satisfy an audit trail.

### 14.4. Timeline-based investigation

When a request fails, correlate:
1. Artifact and environment identity.
2. Config generation used by the request.
3. Config changes before/after the request timestamp.
4. Feature flag revisions.
5. Dependency health/versions.
6. Input metadata.
7. Event/trace timeline.
8. Resource metrics and process state.

This separates bugs caused by configuration changes, deployments, dependencies, data, or load.

## 15. Testing capture and reproducibility

Testing should not just verify that a snapshot was written. Prove that the snapshot accurately reflects applied configuration and can be replayed per contract.

### 15.1. Testing precedence and merging

- Two sources supplying the same key.
- Each source winning in turn by precedence.
- Nested object deep merges.
- List replace/append.
- Missing, null, and empty.
- Unknown keys.
- Transformations and defaults.
- Per-key override policies.

### 15.2. Testing snapshots

- Snapshot records effective values only after validation.
- Snapshot ID and generation are unique within scope.
- Fingerprint is stable under canonical serialization.
- Provenance identifies the winning source accurately.
- Rejected candidates are never marked active.
- Snapshots never mix two generations.
- Requests retain their chosen snapshot when reloads occur.

### 15.3. Testing dynamic updates

- Valid updates activate atomically.
- Invalid updates are rejected.
- Components lacking hot-reload support report requires-restart.
- Workers acknowledge generations.
- In-flight requests follow policy.
- Rollbacks create a clear new generation or rollback state.
- Old-generation resources are cleaned up only after draining.

### 15.4. Security testing

- Secret values never appear in snapshots/logs/traces.
- Nested connection strings are redacted.
- Snapshot access is access-controlled.
- Exported bundles exclude production credentials.
- Retention and deletion policies are enforced.
- Fingerprints do not leak low-entropy secrets.

### 15.5. Replay testing

- Identical artifact, config, and fixtures yield equivalent results under deterministic conditions.
- Different generations produce explainable differences.
- External dependencies are sandboxed or version-pinned.
- Random seeds and clocks are controlled when needed.
- Side effects never reach production.
- Replay reports explicitly document non-reproducible parts.

## 16. Common misconceptions

| Misconception | More Accurate Understanding |
| --- | --- |
| "Saving the config file tells us how the program ran." | Runtimes receive overrides from multiple sources; effective snapshots and provenance are needed. |
| "Resolved config is definitely applied." | Candidates can be rejected or unactivated; distinguish active generations. |
| "Effective value alone explains why it was chosen." | Provenance reveals source, precedence, and transforms per key. |
| "All configuration sources hold equal override rights." | Precedence and policies vary by key and trust level. |
| "Two processes with identical config behave identically." | Artifacts, runtimes, dependencies, inputs, external state, and scheduling also matter. |
| "Identical fingerprints prove everything is identical." | Fingerprints only represent fields included in the canonical snapshot. |
| "You can hash secrets and log the hashes." | Weak secrets can be brute-forced; log secret references/versions and protect fingerprints per policy. |
| "Reloading config just updates variables one by one." | Partial updates create mixed-generation states; prepare and activate atomically. |
| "Every setting can be hot-reloaded." | Some keys need draining or restarts; declare applicability explicitly. |
| "A startup snapshot covers every incident." | Dynamic configs and per-request overrides need matching timelines/generations. |
| "Desired config equals effective config." | Instances may not have received, validated, or activated the desired generation. |
| "A reproduction bundle always reproduces identically." | External state, races, clocks, and nondeterminism may prevent exact reproduction. |
| "Dumping all environment variables is best." | Environments contain secrets and sensitive data; allowlist/redact. |
| "Config drift is always an error." | Regional, tenant, or instance variations can be intentional; compare under scoped policies. |

## 17. Self-check exercises

### Exercise 1. Determining effective configuration

Default timeout is 3 seconds, config file sets 5 seconds, environment sets 8 seconds, and command line sets 10 seconds. System precedence gives command line highest priority.

- What is the effective timeout?
- Why is saving only the config file insufficient?
- What should provenance record?

**Hint:** The effective value is 10 seconds. Record command line as the winning source, all participating sources, and the precedence rule.

### Exercise 2. Candidate and active snapshots

The runtime parses a new config generation cleanly, yet the component fails to create a new listener because the port is already bound.

- Should the new snapshot be marked active?
- Which generation does the process keep running?
- Which states should be recorded?

**Hint:** No. The candidate passed validation yet failed preparation/activation; the old generation stays active if policy allows. Record candidate, validation, prepare failure, and active generation.

### Exercise 3. Dynamic config mid-request

A request starts under generation 10. While processing, the runtime activates generation 11; the request reads timeout before the reload and retry policy after the reload.

- What inconsistency can arise?
- How do per-request snapshots help?
- When is generation 10 freed?

**Hint:** The request mixes two policies. Pin the request to generation 10 from the start; free the old snapshot only after all borrowers finish.

### Exercise 4. Secrets in snapshots

Effective config includes a database password and an external service token.

- What should the snapshot record?
- Why shouldn't plaintext secrets be hashed and logged?
- Which credentials should replays use?

**Hint:** Record secret references/versions and resolution status; hashes of weak secrets can be cracked. Use separate credentials for replay environments.

### Exercise 5. Config drift

Three instances run the same artifact yet show differing configuration fingerprints.

- Which differences might be intentional?
- How should diffs be scoped?
- How do you tell which instance missed an update?

**Hint:** Region, tenant, or resource limits may vary intentionally. Compare desired vs. effective per key policy and generation; track acknowledgement timestamps.

### Exercise 6. Reproducing a timeout

A production request times out. You have the artifact digest, config snapshot, and request ID, but no database snapshot.

- What parts can be reproduced?
- Why can't you claim the replay matches production identically?
- What else is needed?

**Hint:** You can reproduce the binary, config, and input metadata; database state and dependency timings remain different. Safe fixtures/checkpoints, dependency versions, and event timelines are needed if available.

### Exercise 7. Fingerprints and canonicalization

Two snapshots hold identical values yet different key ordering produces different hashes.

- What is the cause?
- What must canonicalization specify?
- Which fields might need exclusion from fingerprints?

**Hint:** Non-deterministic serialization. Canonicalize key order, encoding, numeric types, durations, and defaults; exclude timestamps or secret values per policy.

### Exercise 8. Safe reproduction bundle

An incident involves a database connection and a feature flag.

- What components belong in the bundle?
- How do you protect credentials?
- Where should replay run?

**Hint:** Artifact digest, config/provenance, schema, dependency identities, flag revision, input fixtures, and traces. Use test secrets in an isolated environment, never replaying side effects into production.

## Key takeaways

- Input configuration, resolved configuration, and effective configuration are three distinct states.
- Effective configuration consists of values resolved, validated, and actually activated within a scope/generation.
- Precedence and merge policies must be explicit and may vary per key.
- Provenance explains the source, precedence, and transformations behind each value.
- Snapshots need IDs, generations, schema versions, activation timestamps, effective values, provenance, and fingerprints.
- Dynamic config requires preparation, validation, atomic activation, borrower draining, and rollback policies.
- Requests/jobs should bind to specific generations whenever consistent behavior is required.
- Reproducing behavior also requires appropriate artifact, runtime, OS, dependency, input, external state, and event timeline records.
- Secret snapshots should store only references/versions or redacted placeholders; never log plaintext credentials.
- Config drift should be compared by scope and desired vs. effective state.
- Reproduction bundles must be protected and replayed in isolated environments.
- These principles apply to **the runtime of programs and software in general**, independently of any single programming language.
